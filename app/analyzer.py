from __future__ import annotations

import json
from typing import List

from .llm import BaseLLM
from .schemas import AnalysisResult, EvidenceRecord, SummaryBundle
from .skill_tools import OpinionAnalysisSkillTool


class OpinionAnalyzer:
    def __init__(self, llm: BaseLLM, analysis_tool: OpinionAnalysisSkillTool | None) -> None:
        self.llm = llm
        self.analysis_tool = analysis_tool

    def analyze(self, records: List[EvidenceRecord], summary: SummaryBundle, output_dir) -> AnalysisResult:
        metrics = self.analysis_tool.analyze(records, output_dir) if self.analysis_tool else self._fallback_metrics(records)
        payload = {"summary": summary.to_dict(), "metrics": metrics}
        try:
            interpretation = self.llm.generate_json("analyst_interpretation", payload)
        except Exception:
            interpretation = self._heuristic_interpretation(metrics)
        return AnalysisResult(
            risk_level=interpretation.get("risk_level", metrics.get("risk_level", "medium")),
            risk_score=float(interpretation.get("risk_score", metrics.get("risk_score", 50.0))),
            sentiment_breakdown=metrics.get("sentiment_breakdown", {}),
            source_breakdown=metrics.get("source_breakdown", {}),
            platform_breakdown=metrics.get("platform_breakdown", {}),
            keyword_frequency=metrics.get("keyword_frequency", []),
            topic_clusters=metrics.get("topic_clusters", []),
            burst_points=metrics.get("burst_points", []),
            narratives=self._normalize_text_list(interpretation.get("narratives", [])),
            recommendations=self._normalize_text_list(interpretation.get("recommendations", [])),
            diagnostics=self._normalize_text_list(interpretation.get("diagnostics", [])) + self._normalize_text_list(metrics.get("diagnostics", [])),
            raw_metrics=metrics,
        )

    @staticmethod
    def _normalize_text_list(items) -> List[str]:
        if items is None:
            return []
        if isinstance(items, str):
            return [items]
        if not isinstance(items, list):
            items = [items]
        normalized: List[str] = []
        for item in items:
            if item is None:
                continue
            if isinstance(item, str):
                text = item.strip()
            elif isinstance(item, dict):
                parts = [str(value).strip() for value in item.values() if str(value).strip()]
                text = " | ".join(parts) if parts else json.dumps(item, ensure_ascii=False)
            else:
                text = str(item).strip()
            if text:
                normalized.append(text)
        return normalized

    @staticmethod
    def _heuristic_interpretation(metrics: dict) -> dict:
        breakdown = metrics.get("sentiment_breakdown", {})
        total = sum(breakdown.values()) or 1
        negative = breakdown.get("negative", 0)
        risk_score = round(35 + 65 * negative / total, 2)
        risk_level = "high" if risk_score >= 70 else "medium" if risk_score >= 45 else "low"
        return {
            "risk_level": risk_level,
            "risk_score": risk_score,
            "narratives": [
                "需要重点观察负面样本是否继续扩散到更多平台。",
                "如果爆点主要来自少数高互动帖子，优先处理头部节点即可。",
            ],
            "recommendations": [
                "补抓评论区与官方声明页面，完善证据链。",
                "按平台拆分负面主题，分别制定回应策略。",
            ],
            "diagnostics": ["analysis_tool_unavailable"],
        }

    @staticmethod
    def _fallback_metrics(records: List[EvidenceRecord]) -> dict:
        pos_words = {"好", "推荐", "满意", "喜欢", "靠谱", "值得", "真实", "改善"}
        neg_words = {"差", "翻车", "投诉", "恶心", "坑人", "避雷", "有毒", "失望", "维权", "崩"}
        sentiment_breakdown = {"positive": 0, "neutral": 0, "negative": 0}
        source_breakdown = {}
        platform_breakdown = {}
        for record in records:
            text = f"{record.title} {record.content}"
            pos = sum(word in text for word in pos_words)
            neg = sum(word in text for word in neg_words)
            if neg > pos:
                sentiment_breakdown["negative"] += 1
            elif pos > neg:
                sentiment_breakdown["positive"] += 1
            else:
                sentiment_breakdown["neutral"] += 1
            source_breakdown[record.source] = source_breakdown.get(record.source, 0) + 1
            key = record.platform or record.source
            platform_breakdown[key] = platform_breakdown.get(key, 0) + 1
        return {
            "risk_level": "medium",
            "risk_score": 50.0,
            "sentiment_breakdown": sentiment_breakdown,
            "source_breakdown": source_breakdown,
            "platform_breakdown": platform_breakdown,
            "keyword_frequency": [],
            "topic_clusters": [],
            "burst_points": [],
            "diagnostics": ["fallback_metrics_only"],
        }
