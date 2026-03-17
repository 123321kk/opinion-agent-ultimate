from __future__ import annotations

from pathlib import Path

from .schemas import PipelineRun
from .utils import save_json, save_text


class ReportWriter:
    def write(self, run: PipelineRun, output_dir: Path) -> None:
        output_dir.mkdir(parents=True, exist_ok=True)
        save_json(output_dir / "run.json", run.to_dict())
        save_text(output_dir / "report.md", self._build_markdown(run))

    @staticmethod
    def _build_markdown(run: PipelineRun) -> str:
        plan = run.plan
        analysis = run.analysis
        summary = run.summary
        lines = [
            f"# 舆情分析报告：{run.query}",
            "",
            f"- 生成时间：{run.created_at}",
            f"- 风险等级：**{analysis.risk_level}**",
            f"- 风险分：**{analysis.risk_score}**",
            f"- 证据量：**{len(run.records)}**",
            "",
        ]
        if run.notices:
            lines.extend(["## 注意", ""])
            for notice in run.notices:
                lines.append(f"- {notice}")
            lines.append("")
        lines.extend(
            [
                "## 1. 计划器输出",
                "",
                f"- 背景摘要：{plan.background_summary or '无'}",
                f"- 关键词扩展：{', '.join(plan.expanded_keywords)}",
                f"- 风险维度：{', '.join(plan.risk_dimensions)}",
                f"- 分析备注：{'; '.join(plan.analyst_notes)}",
                "",
                "## 2. 检索与证据概览",
                "",
                f"- 本地查询：{', '.join(plan.local_queries)}",
                f"- 在线查询数：{len(plan.search_queries)}",
                f"- 来源分布：{analysis.source_breakdown}",
                f"- 平台分布：{analysis.platform_breakdown}",
                "",
                "## 3. 总结器输出",
                "",
                summary.overview,
                "",
                "### 主题归纳",
                "",
            ]
        )
        for theme in summary.themes:
            lines.extend(
                [
                    f"#### {theme.name}",
                    "",
                    theme.description,
                    "",
                    f"- 证据ID：{', '.join(theme.evidence_ids)}",
                    f"- 关键摘录：{'；'.join(theme.notable_quotes)}",
                    "",
                ]
            )
        lines.extend(
            [
                "## 4. 分析器输出",
                "",
                f"- 情绪分布：{analysis.sentiment_breakdown}",
                f"- 核心叙事：{'；'.join(ReportWriter._stringify_items(analysis.narratives))}",
                f"- 建议动作：{'；'.join(ReportWriter._stringify_items(analysis.recommendations))}",
                "",
                "### 热词频次",
                "",
            ]
        )
        for item in analysis.keyword_frequency[:15]:
            lines.append(f"- {item.get('keyword')}: {item.get('count')}")
        lines.extend(["", "### 主题簇", ""])
        for cluster in analysis.topic_clusters[:10]:
            lines.append(f"- {cluster}")
        lines.extend(["", "### 爆点/突变", ""])
        for burst in analysis.burst_points[:10]:
            lines.append(f"- {burst}")
        lines.extend(["", "## 5. 数据缺口", ""])
        for gap in summary.data_gaps:
            lines.append(f"- {gap}")
        lines.extend(["", "## 6. 证据附录", ""])
        for record in run.records[:30]:
            lines.extend(
                [
                    f"### {record.record_id} | {record.title or '(无标题)'}",
                    "",
                    f"- 来源：{record.source}",
                    f"- 平台：{record.platform or '未知'}",
                    f"- 链接：{record.url or '无'}",
                    f"- 摘要：{record.short_text(220)}",
                    "",
                ]
            )
        if analysis.diagnostics:
            lines.extend(["## 7. 诊断", ""])
            for item in analysis.diagnostics:
                lines.append(f"- {item}")
        if run.retrieval_diagnostics:
            if not analysis.diagnostics:
                lines.extend(["## 7. 诊断", ""])
            for item in run.retrieval_diagnostics:
                lines.append(f"- {item}")
        return "\n".join(lines)

    @staticmethod
    def _stringify_items(items) -> list[str]:
        normalized: list[str] = []
        for item in items or []:
            if item is None:
                continue
            if isinstance(item, str):
                text = item.strip()
            elif isinstance(item, dict):
                text = " | ".join(str(value).strip() for value in item.values() if str(value).strip())
            else:
                text = str(item).strip()
            if text:
                normalized.append(text)
        return normalized
