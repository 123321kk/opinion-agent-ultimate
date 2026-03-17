from __future__ import annotations

from typing import List

from .llm import BaseLLM
from .schemas import ResearchPlan, SearchQuery
from .search_adapters import SearchProvider
from .settings import Settings
from .utils import extract_meaningful_query_terms, extract_subject_term, safe_excerpt


class KeywordPlanner:
    def __init__(self, llm: BaseLLM, settings: Settings, search_provider: SearchProvider | None = None) -> None:
        self.llm = llm
        self.settings = settings
        self.search_provider = search_provider

    def plan(self, query: str, platforms: List[str] | None = None) -> ResearchPlan:
        platforms = platforms or ["小红书", "抖音", "B站", "贴吧", "头条", "快手"]
        seed_keywords = self._seed_keywords(query)
        background_hits = []
        if self.search_provider:
            probe = SearchQuery(
                text=query,
                platform=None,
                freshness_days=7,
                max_results=self.settings.planner_probe_limit,
                site_filters=[],
                reason="planner_probe",
            )
            try:
                background_hits = self.search_provider.search(probe)
            except Exception:
                background_hits = []
        background_summary = self._background_summary(background_hits)
        payload = {
            "query": query,
            "platforms": platforms,
            "seed_keywords": seed_keywords,
            "background_summary": background_summary,
        }
        try:
            llm_output = self.llm.generate_json("research_plan", payload)
            return self._normalize_plan(query, self._from_dict(query, llm_output))
        except Exception:
            return self._normalize_plan(query, self._heuristic_plan(query, seed_keywords, background_summary, platforms))

    @staticmethod
    def _from_dict(query: str, payload: dict) -> ResearchPlan:
        query_rows = payload.get("ranked_search_queries") or payload.get("search_queries") or []
        return ResearchPlan(
            original_query=query,
            background_summary=payload.get("background_summary", ""),
            expanded_keywords=payload.get("expanded_keywords", []),
            negative_keywords=payload.get("negative_keywords", []),
            local_queries=payload.get("local_queries", []),
            search_queries=[SearchQuery(**item) for item in query_rows],
            risk_dimensions=payload.get("risk_dimensions", []),
            crawl_urls=payload.get("crawl_urls", []),
            analyst_notes=payload.get("analyst_notes", []),
        )

    def _heuristic_plan(self, query: str, seed_keywords: List[str], background_summary: str, platforms: List[str]) -> ResearchPlan:
        expanded = list(dict.fromkeys(seed_keywords + self._manual_expansions(query)))
        search_queries = self._event_search_queries(query)
        if not search_queries:
            search_queries = self._fallback_search_queries(expanded, platforms)
        return ResearchPlan(
            original_query=query,
            background_summary=background_summary or "尚无背景摘要，先按主题词试探检索。",
            expanded_keywords=expanded,
            negative_keywords=["广告", "小说", "游戏下载", "影视混剪"],
            local_queries=expanded[:6],
            search_queries=search_queries[:12],
            risk_dimensions=["负面投诉", "争议扩散", "事实核验", "官方回应", "跨平台搬运", "KOL带节奏"],
            analyst_notes=[
                "优先围绕事件事实词检索，不再默认拼接平台名。",
                "只对高价值页面调用浏览器抓取，降低风险与成本。",
            ],
        )

    @staticmethod
    def _background_summary(records: List) -> str:
        if not records:
            return ""
        return " | ".join(f"{record.source}:{safe_excerpt(record.title or record.content, 80)}" for record in records[:3])

    @staticmethod
    def _seed_keywords(query: str) -> List[str]:
        keywords = extract_meaningful_query_terms(query)
        return keywords or [query]

    @staticmethod
    def _normalize_plan(query: str, plan: ResearchPlan) -> ResearchPlan:
        normalized_keywords = KeywordPlanner._seed_keywords(query)
        search_queries = KeywordPlanner._normalize_search_queries(query, plan.search_queries)
        if not search_queries:
            search_queries = KeywordPlanner._event_search_queries(query)
        return ResearchPlan(
            original_query=plan.original_query,
            background_summary=plan.background_summary,
            expanded_keywords=normalized_keywords,
            negative_keywords=plan.negative_keywords,
            local_queries=normalized_keywords[:6],
            search_queries=search_queries[:12],
            risk_dimensions=plan.risk_dimensions,
            crawl_urls=plan.crawl_urls,
            analyst_notes=plan.analyst_notes,
        )

    @staticmethod
    def _normalize_search_queries(query: str, items: List[SearchQuery]) -> List[SearchQuery]:
        subject = extract_subject_term(query)
        terms = extract_meaningful_query_terms(query)
        normalized: List[SearchQuery] = []
        seen = set()
        for item in items or []:
            text = " ".join(part for part in (item.text or "").split() if part).strip()
            if not text or text in seen:
                continue
            if item.platform:
                continue
            if subject and subject not in text:
                continue
            if not any(term in text for term in terms[:6]):
                continue
            seen.add(text)
            normalized.append(
                SearchQuery(
                    text=text,
                    platform=None,
                    freshness_days=max(item.freshness_days, 14),
                    max_results=min(max(item.max_results, 6), 10),
                    site_filters=item.site_filters or [],
                    reason=item.reason or f"围绕 {subject or query} 事件事实检索",
                )
            )
        return normalized[:10]

    @staticmethod
    def _event_search_queries(query: str) -> List[SearchQuery]:
        terms = extract_meaningful_query_terms(query)
        subject = extract_subject_term(query)
        incident_terms = [term for term in terms if term != subject and term != query]
        if not subject or not incident_terms:
            return []
        phrase_pool = [
            f"{subject} {' '.join(term for term in ['员工', '猝死'] if term in incident_terms)}".strip(),
            f"{subject} {' '.join(term for term in ['加班', '猝死'] if term in incident_terms)}".strip(),
            f"{subject} {' '.join(term for term in incident_terms[:2])}".strip(),
            f"{subject} {incident_terms[0]} 官方回应",
            f"{subject} {incident_terms[0]} 时间线",
            query,
        ]
        queries: List[SearchQuery] = []
        seen = set()
        for phrase in phrase_pool:
            text = " ".join(part for part in phrase.split() if part).strip()
            if not text or text in seen:
                continue
            seen.add(text)
            queries.append(
                SearchQuery(
                    text=text,
                    platform=None,
                    freshness_days=30,
                    max_results=8,
                    reason=f"围绕 {subject} 事件事实与回应检索真实外部证据",
                )
            )
        return queries

    @staticmethod
    def _fallback_search_queries(expanded: List[str], platforms: List[str]) -> List[SearchQuery]:
        search_queries: List[SearchQuery] = []
        for keyword in expanded[:6]:
            search_queries.append(
                SearchQuery(
                    text=keyword,
                    platform=None,
                    freshness_days=14,
                    max_results=6,
                    reason=f"检查 {keyword} 的公开讨论",
                )
            )
        return search_queries

    @staticmethod
    def _manual_expansions(query: str) -> List[str]:
        items: List[str] = []
        hints = {
            "危机": ["官方回应", "热搜", "舆情", "删帖", "公关"],
            "风波": ["争议", "回应", "时间线", "复盘"],
            "投诉": ["维权", "客服", "退款", "证据"],
            "翻车": ["测评", "吐槽", "避雷", "真实体验"],
            "猝死": ["官方回应", "时间线", "调查", "赔偿"],
            "加班": ["劳动", "过劳", "工时", "劳动仲裁"],
            "员工": ["知情人", "HR", "工位", "工厂"],
            "食品": ["配料表", "检测", "添加剂", "安全"],
            "咖啡": ["成分", "口感", "过敏", "门店"],
            "品牌": ["价格", "质量", "售后", "口碑"],
        }
        for marker, expansions in hints.items():
            if marker in query:
                items.extend(expansions)
        return list(dict.fromkeys(items))
