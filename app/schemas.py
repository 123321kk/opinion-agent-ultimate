from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


@dataclass(slots=True)
class SearchQuery:
    text: str
    platform: Optional[str] = None
    freshness_days: int = 7
    max_results: int = 10
    site_filters: List[str] = field(default_factory=list)
    reason: str = ""


@dataclass(slots=True)
class ResearchPlan:
    original_query: str
    background_summary: str
    expanded_keywords: List[str]
    negative_keywords: List[str]
    local_queries: List[str]
    search_queries: List[SearchQuery]
    risk_dimensions: List[str]
    crawl_urls: List[str] = field(default_factory=list)
    analyst_notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        payload = asdict(self)
        payload["search_queries"] = [asdict(item) for item in self.search_queries]
        return payload


@dataclass(slots=True)
class EvidenceRecord:
    record_id: str
    source: str
    platform: Optional[str]
    title: str
    content: str
    url: str = ""
    snippet: str = ""
    author: str = ""
    published_at: str = ""
    evidence_type: str = "manual"
    engagement: Dict[str, Any] = field(default_factory=dict)
    keywords: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    vector: List[float] = field(default_factory=list)

    def short_text(self, limit: int = 180) -> str:
        text = (self.content or self.snippet or self.title).strip()
        return text[:limit] + ("..." if len(text) > limit else "")

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class SummaryTheme:
    name: str
    description: str
    evidence_ids: List[str]
    notable_quotes: List[str] = field(default_factory=list)


@dataclass(slots=True)
class SummaryBundle:
    overview: str
    themes: List[SummaryTheme]
    data_gaps: List[str]
    evidence_count: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "overview": self.overview,
            "themes": [asdict(item) for item in self.themes],
            "data_gaps": self.data_gaps,
            "evidence_count": self.evidence_count,
        }


@dataclass(slots=True)
class AnalysisResult:
    risk_level: str
    risk_score: float
    sentiment_breakdown: Dict[str, int]
    source_breakdown: Dict[str, int]
    platform_breakdown: Dict[str, int]
    keyword_frequency: List[Dict[str, Any]]
    topic_clusters: List[Dict[str, Any]]
    burst_points: List[Dict[str, Any]]
    narratives: List[str]
    recommendations: List[str]
    diagnostics: List[str] = field(default_factory=list)
    raw_metrics: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class PipelineRun:
    query: str
    created_at: str
    plan: ResearchPlan
    records: List[EvidenceRecord]
    summary: SummaryBundle
    analysis: AnalysisResult
    output_dir: str
    notices: List[str] = field(default_factory=list)
    retrieval_diagnostics: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "query": self.query,
            "created_at": self.created_at,
            "plan": self.plan.to_dict(),
            "records": [record.to_dict() for record in self.records],
            "summary": self.summary.to_dict(),
            "analysis": self.analysis.to_dict(),
            "output_dir": self.output_dir,
            "notices": self.notices,
            "retrieval_diagnostics": self.retrieval_diagnostics,
        }



def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
