from __future__ import annotations

import sys
from dataclasses import dataclass, field
from typing import List

from .llm import BaseLLM
from .schemas import EvidenceRecord, ResearchPlan
from .search_adapters import SearchProvider
from .settings import Settings
from .skill_tools import CrawlerSkillTool
from .utils import (
    BOILERPLATE_MARKERS,
    NOISE_HOST_KEYWORDS,
    NOISE_TEXT_KEYWORDS,
    dedupe_records,
    extract_meaningful_query_terms,
    extract_subject_term,
    hostname_from_url,
)
from .vector_store import LocalHashVectorStore


@dataclass(slots=True)
class RetrievalBundle:
    local_hits: List[EvidenceRecord] = field(default_factory=list)
    search_hits: List[EvidenceRecord] = field(default_factory=list)
    crawl_hits: List[EvidenceRecord] = field(default_factory=list)
    diagnostics: List[str] = field(default_factory=list)

    @property
    def merged(self) -> List[EvidenceRecord]:
        return dedupe_records(self.crawl_hits + self.local_hits + self.search_hits)


class HybridRetriever:
    llm_denoise_limit = 12

    def __init__(
        self,
        vector_store: LocalHashVectorStore | None,
        search_provider: SearchProvider | None,
        crawler_tool: CrawlerSkillTool | None,
        settings: Settings,
        llm: BaseLLM | None = None,
        enable_llm_denoise: bool = False,
    ) -> None:
        self.vector_store = vector_store
        self.search_provider = search_provider
        self.crawler_tool = crawler_tool
        self.settings = settings
        self.llm = llm
        self.enable_llm_denoise = enable_llm_denoise

    def retrieve(self, plan: ResearchPlan) -> RetrievalBundle:
        bundle = RetrievalBundle()

        if self.vector_store:
            for local_query in plan.local_queries[:6]:
                bundle.local_hits.extend(self.vector_store.search(local_query, k=5))
            bundle.local_hits = dedupe_records(bundle.local_hits)
        else:
            bundle.diagnostics.append("local_vector_search_disabled")

        if self.search_provider:
            for search_query in plan.search_queries:
                try:
                    bundle.search_hits.extend(self.search_provider.search(search_query))
                except Exception as exc:
                    bundle.diagnostics.append(f"search_failed:{search_query.text}:{exc}")
            filtered_hits = []
            for record in bundle.search_hits:
                if self._keep_search_record(record, plan):
                    filtered_hits.append(record)
                else:
                    bundle.diagnostics.append(f"search_filtered:{record.url or record.title}")
            if self.enable_llm_denoise and self.llm and self.llm.available():
                llm_filtered_hits = []
                for index, record in enumerate(filtered_hits):
                    if index >= self.llm_denoise_limit or self._llm_keep_record(record, plan):
                        llm_filtered_hits.append(record)
                    else:
                        bundle.diagnostics.append(f"llm_denoise_filtered:{record.url or record.title}")
                filtered_hits = llm_filtered_hits
            bundle.search_hits = filtered_hits
            bundle.search_hits = dedupe_records(bundle.search_hits)
        else:
            bundle.diagnostics.append("search_provider_disabled")

        if self.crawler_tool:
            crawl_candidates = [
                record
                for record in bundle.search_hits
                if record.url and record.source in {"ddgs", "serpapi"}
            ][: self.settings.crawl_limit]
            if not crawl_candidates:
                bundle.diagnostics.append("crawler_skipped:no_real_search_urls")
            total_candidates = len(crawl_candidates)
            for index, record in enumerate(crawl_candidates, start=1):
                self._log_progress(
                    f"[crawler] {index}/{total_candidates} 开始抓取: {record.title or '(无标题)'} | {record.url}"
                )
                try:
                    crawled = self.crawler_tool.crawl(
                        record.url,
                        platform_hint=record.platform or record.source,
                        title_hint=record.title,
                        prefer_selenium=True,
                    )
                    if self._is_useful_crawl_record(crawled, plan):
                        should_keep = True
                        if self.enable_llm_denoise and self.llm and self.llm.available():
                            should_keep = len(bundle.crawl_hits) >= self.llm_denoise_limit or self._llm_keep_record(crawled, plan)
                        if should_keep:
                            bundle.crawl_hits.append(crawled)
                            self._log_progress(
                                f"[crawler] {index}/{total_candidates} 抓取成功并保留: {record.url}"
                            )
                        else:
                            bundle.diagnostics.append(f"llm_denoise_filtered:{record.url}")
                            self._log_progress(
                                f"[crawler] {index}/{total_candidates} 被 LLM 去噪丢弃: {record.url}"
                            )
                    else:
                        bundle.diagnostics.append(f"crawl_discarded_low_quality:{record.url}")
                        self._log_progress(
                            f"[crawler] {index}/{total_candidates} 正文质量不足，已丢弃: {record.url}"
                        )
                    crawl_errors = crawled.metadata.get("errors", [])
                    if crawl_errors:
                        bundle.diagnostics.extend(
                            f"crawl_warning:{record.url}:{error}" for error in crawl_errors
                        )
                        self._log_progress(
                            f"[crawler] {index}/{total_candidates} 抓取有告警: {record.url}"
                        )
                except Exception as exc:
                    bundle.diagnostics.append(f"crawl_failed:{record.url}:{exc}")
                    self._log_progress(
                        f"[crawler] {index}/{total_candidates} 抓取失败: {record.url} | {exc}"
                    )
            if bundle.crawl_hits:
                bundle.diagnostics.append(f"crawl_success_count:{len(bundle.crawl_hits)}")
        else:
            bundle.diagnostics.append("crawler_tool_disabled")

        if bundle.crawl_hits and self.vector_store:
            self.vector_store.upsert(bundle.crawl_hits)
        return bundle

    def _keep_search_record(self, record: EvidenceRecord, plan: ResearchPlan) -> bool:
        if record.source == "manual-seed":
            return True
        host = hostname_from_url(record.url)
        text = " ".join(filter(None, [record.title, record.content, record.snippet, record.url])).lower()
        if any(item in host for item in NOISE_HOST_KEYWORDS):
            return False
        if any(keyword.lower() in text for keyword in NOISE_TEXT_KEYWORDS):
            return False
        query = plan.original_query
        subject = extract_subject_term(query)
        terms = extract_meaningful_query_terms(query)
        incident_terms = [term for term in terms if term not in {subject, query}]
        if subject and subject.lower() not in text:
            return False
        if incident_terms and not any(term.lower() in text for term in incident_terms):
            return False
        return True

    def _is_useful_crawl_record(self, record: EvidenceRecord, plan: ResearchPlan) -> bool:
        text = (record.content or "").strip()
        if len(text) < 180:
            return False
        lowered = text.lower()
        boilerplate_hits = sum(marker.lower() in lowered for marker in BOILERPLATE_MARKERS)
        query_terms = extract_meaningful_query_terms(plan.original_query)
        query_hits = sum(term.lower() in lowered for term in query_terms[:5])
        first_chunk = lowered[:240]
        first_chunk_boilerplate = sum(marker.lower() in first_chunk for marker in BOILERPLATE_MARKERS)
        if first_chunk_boilerplate >= 4 and query_hits <= 1:
            return False
        if boilerplate_hits >= 8 and query_hits <= 1:
            return False
        return True

    def _llm_keep_record(self, record: EvidenceRecord, plan: ResearchPlan) -> bool:
        try:
            payload = {
                "query": plan.original_query,
                "title": record.title,
                "content": record.short_text(800),
                "url": record.url,
                "source": record.source,
                "evidence_type": record.evidence_type,
            }
            result = self.llm.generate_json("evidence_relevance", payload)
            return bool(result.get("keep"))
        except Exception:
            return True

    @staticmethod
    def _log_progress(message: str) -> None:
        print(message, file=sys.stderr, flush=True)
