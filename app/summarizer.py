from __future__ import annotations

from typing import List

from .llm import BaseLLM
from .schemas import EvidenceRecord, SummaryBundle, SummaryTheme
from .utils import safe_excerpt, top_keywords


class EvidenceSummarizer:
    def __init__(self, llm: BaseLLM) -> None:
        self.llm = llm

    def summarize(self, records: List[EvidenceRecord]) -> SummaryBundle:
        payload = {
            "records": [record.to_dict() for record in records],
        }
        try:
            data = self.llm.generate_json("evidence_summary", payload)
            themes = [SummaryTheme(**item) for item in data.get("themes", [])]
            return SummaryBundle(
                overview=data.get("overview", ""),
                themes=themes,
                data_gaps=data.get("data_gaps", []),
                evidence_count=data.get("evidence_count", len(records)),
            )
        except Exception:
            return self._heuristic_summary(records)

    @staticmethod
    def _heuristic_summary(records: List[EvidenceRecord]) -> SummaryBundle:
        keywords = top_keywords([f"{record.title} {record.content}" for record in records], limit=8)
        themes: List[SummaryTheme] = []
        for entry in keywords[:4]:
            keyword = entry["keyword"]
            matched = [record for record in records if keyword in f"{record.title} {record.content}"][:4]
            if not matched:
                continue
            themes.append(
                SummaryTheme(
                    name=keyword,
                    description=f"围绕 {keyword} 的讨论最密集，包含体验反馈与争议观点。",
                    evidence_ids=[record.record_id for record in matched],
                    notable_quotes=[safe_excerpt(record.content, 60) for record in matched[:2]],
                )
            )
        if not themes and records:
            themes.append(
                SummaryTheme(
                    name="整体讨论",
                    description="当前样本有限，先给出整体讨论概览。",
                    evidence_ids=[record.record_id for record in records[:3]],
                    notable_quotes=[safe_excerpt(record.content, 60) for record in records[:2]],
                )
            )
        overview = f"共归纳 {len(records)} 条证据，主题集中在 {', '.join(theme.name for theme in themes[:3]) or '总体口碑'}。"
        return SummaryBundle(
            overview=overview,
            themes=themes,
            data_gaps=["缺少评论互动链路", "缺少曝光量口径统一的数据"],
            evidence_count=len(records),
        )
