from __future__ import annotations

import itertools
import json
import urllib.parse
import urllib.request
from pathlib import Path
from typing import List, Sequence

from .schemas import EvidenceRecord, SearchQuery
from .utils import records_from_dicts, safe_excerpt, tokenize


class SearchProvider:
    def search(self, query: SearchQuery) -> List[EvidenceRecord]:
        raise NotImplementedError


class ManualSearchProvider(SearchProvider):
    def __init__(self, data_path: Path) -> None:
        self.records = records_from_dicts(json.loads(data_path.read_text(encoding="utf-8")) if data_path.suffix == ".json" else [])
        if not self.records:
            from .utils import load_jsonl

            self.records = records_from_dicts(load_jsonl(data_path))

    def search(self, query: SearchQuery) -> List[EvidenceRecord]:
        q_tokens = set(tokenize(query.text))
        scored = []
        for record in self.records:
            text = f"{record.title} {record.content} {record.snippet}"
            tokens = set(tokenize(text))
            score = len(q_tokens & tokens)
            if query.platform and record.platform and query.platform not in (record.platform, record.source):
                score -= 1
            if score > 0:
                scored.append((score, record))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [record for _, record in scored[: query.max_results]]


class DDGSSearchProvider(SearchProvider):
    def __init__(self, region: str = "cn-zh", timeout_seconds: int = 10) -> None:
        self.region = region
        self.timeout_seconds = timeout_seconds

    def search(self, query: SearchQuery) -> List[EvidenceRecord]:
        try:
            from ddgs import DDGS  # type: ignore
        except ImportError as exc:
            raise RuntimeError("Install ddgs to use DDGSSearchProvider.") from exc
        q = query.text
        if query.site_filters:
            q += " " + " OR ".join(f"site:{domain}" for domain in query.site_filters)
        results = DDGS(timeout=self.timeout_seconds).text(
            q,
            region=self.region,
            max_results=query.max_results,
        )
        records: List[EvidenceRecord] = []
        for idx, item in enumerate(results, start=1):
            title = item.get("title", "")
            body = item.get("body", "")
            href = item.get("href", "")
            records.append(
                EvidenceRecord(
                    record_id=f"ddgs-{abs(hash((query.text, idx, href)))}",
                    source="ddgs",
                    platform=query.platform,
                    title=title,
                    content=body,
                    url=href,
                    snippet=safe_excerpt(body, 180),
                    evidence_type="search_snippet",
                    metadata={"search_provider": "ddgs"},
                )
            )
        return records


class SerpAPISearchProvider(SearchProvider):
    def __init__(self, api_key: str, engine: str = "bing") -> None:
        self.api_key = api_key
        self.engine = engine

    def search(self, query: SearchQuery) -> List[EvidenceRecord]:
        if not self.api_key:
            raise RuntimeError("SERPAPI_API_KEY is missing.")
        q = query.text
        if query.site_filters:
            q += " " + " OR ".join(f"site:{domain}" for domain in query.site_filters)
        params = {
            "engine": self.engine,
            "q": q,
            "api_key": self.api_key,
            "count": query.max_results,
        }
        url = "https://serpapi.com/search.json?" + urllib.parse.urlencode(params)
        with urllib.request.urlopen(url, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
        organic = payload.get("organic_results", []) or payload.get("results", [])
        records: List[EvidenceRecord] = []
        for idx, item in enumerate(organic, start=1):
            title = item.get("title", "")
            snippet = item.get("snippet", item.get("description", ""))
            link = item.get("link", item.get("url", ""))
            records.append(
                EvidenceRecord(
                    record_id=f"serpapi-{abs(hash((query.text, idx, link)))}",
                    source="serpapi",
                    platform=query.platform,
                    title=title,
                    content=snippet,
                    url=link,
                    snippet=safe_excerpt(snippet, 180),
                    evidence_type="search_snippet",
                    metadata={"search_provider": "serpapi"},
                )
            )
        return records


class CompositeSearchProvider(SearchProvider):
    def __init__(self, providers: Sequence[SearchProvider]) -> None:
        self.providers = list(providers)

    def search(self, query: SearchQuery) -> List[EvidenceRecord]:
        seen = set()
        merged: List[EvidenceRecord] = []
        for provider in self.providers:
            for record in provider.search(query):
                key = record.url or record.record_id
                if key in seen:
                    continue
                seen.add(key)
                merged.append(record)
        return list(itertools.islice(merged, query.max_results))
