from __future__ import annotations

from pathlib import Path

from .analyzer import OpinionAnalyzer
from .planner import KeywordPlanner
from .report_writer import ReportWriter
from .retriever import HybridRetriever
from .schemas import PipelineRun, utc_now_iso
from .settings import Settings
from .summarizer import EvidenceSummarizer
from .utils import slugify


class OpinionPipeline:
    def __init__(
        self,
        planner: KeywordPlanner,
        retriever: HybridRetriever,
        summarizer: EvidenceSummarizer,
        analyzer: OpinionAnalyzer,
        reporter: ReportWriter,
        settings: Settings,
    ) -> None:
        self.planner = planner
        self.retriever = retriever
        self.summarizer = summarizer
        self.analyzer = analyzer
        self.reporter = reporter
        self.settings = settings

    def run(self, query: str, platforms=None) -> PipelineRun:
        plan = self.planner.plan(query, platforms=platforms)
        retrieval = self.retriever.retrieve(plan)
        records = retrieval.merged
        notices = self._build_notices(records, retrieval.diagnostics)
        summary = self.summarizer.summarize(records)
        run_id = f"{slugify(query)}_{utc_now_iso().replace(':', '').replace('-', '')}"
        output_dir = self.settings.output_dir / run_id
        analysis = self.analyzer.analyze(records, summary, output_dir)
        run = PipelineRun(
            query=query,
            created_at=utc_now_iso(),
            plan=plan,
            records=records,
            summary=summary,
            analysis=analysis,
            output_dir=str(output_dir),
            notices=notices,
            retrieval_diagnostics=retrieval.diagnostics,
        )
        self.reporter.write(run, output_dir)
        return run

    @staticmethod
    def _build_notices(records, diagnostics) -> list[str]:
        real_sources = [record for record in records if record.source != "manual-seed"]
        notices: list[str] = []
        if not real_sources:
            notices.append("未检索到真实外部证据；当前结果不能代表真实舆情，请检查搜索配置、网络连通性或切换到 demo/mock 模式。")
        if records and all(record.source == "manual-seed" for record in records):
            notices.append("当前证据全部来自 manual seed 样例库，仅适合演示，不适合真实分析。")
        if "search_provider_disabled" in diagnostics:
            notices.append("在线搜索未启用，系统当前不会查询真实外部舆情。")
        crawl_failures = [item for item in diagnostics if item.startswith("crawl_failed:")]
        if crawl_failures:
            notices.append("详情页抓取存在失败记录；当前报告可能主要基于搜索摘要，而不是完整页面正文。")
        crawl_warnings = [item for item in diagnostics if item.startswith("crawl_warning:")]
        if crawl_warnings:
            notices.append("部分详情页抓取已降级或存在浏览器告警，请结合诊断信息判断正文是否完整。")
        return notices
