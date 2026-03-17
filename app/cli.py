from __future__ import annotations

import argparse
import json
from .analyzer import OpinionAnalyzer
from .llm import DeepSeekLLM, MockLLM
from .pipeline import OpinionPipeline
from .planner import KeywordPlanner
from .report_writer import ReportWriter
from .retriever import HybridRetriever
from .search_adapters import CompositeSearchProvider, DDGSSearchProvider, ManualSearchProvider, SerpAPISearchProvider
from .settings import load_settings
from .skill_tools import CrawlerSkillTool, OpinionAnalysisSkillTool
from .summarizer import EvidenceSummarizer



def build_pipeline(mock: bool = False, demo: bool = False, llm_denoise: bool | None = None):
    settings = load_settings()
    if mock or not settings.deepseek_api_key:
        llm = MockLLM()
    else:
        llm = DeepSeekLLM(settings.deepseek_api_key, settings.deepseek_base_url, settings.deepseek_model)

    providers = []
    manual_path = settings.data_dir / "seed_records.jsonl"
    use_demo_data = mock or demo
    if use_demo_data and manual_path.exists():
        providers.append(ManualSearchProvider(manual_path))
    if settings.search_backend == "ddgs":
        providers.append(DDGSSearchProvider(region=settings.ddgs_region, timeout_seconds=settings.ddgs_timeout_seconds))
    elif settings.search_backend == "serpapi":
        providers.append(SerpAPISearchProvider(api_key=settings.serpapi_key))

    search_provider = CompositeSearchProvider(providers) if providers else None
    vector_store = None

    crawler_tool = None
    crawler_skill_dir = settings.skills_dir / "selenium-opinion-crawler"
    if crawler_skill_dir.exists():
        crawler_tool = CrawlerSkillTool(crawler_skill_dir, timeout_seconds=settings.crawler_timeout_seconds)

    analysis_tool = None
    analysis_skill_dir = settings.skills_dir / "opinion-analysis-toolkit"
    if analysis_skill_dir.exists():
        analysis_tool = OpinionAnalysisSkillTool(analysis_skill_dir)

    planner = KeywordPlanner(llm=llm, settings=settings, search_provider=search_provider)
    retriever = HybridRetriever(
        vector_store=vector_store,
        search_provider=search_provider,
        crawler_tool=crawler_tool,
        settings=settings,
        llm=llm,
        enable_llm_denoise=settings.enable_llm_denoise if llm_denoise is None else llm_denoise,
    )
    summarizer = EvidenceSummarizer(llm=llm)
    analyzer = OpinionAnalyzer(llm=llm, analysis_tool=analysis_tool)
    reporter = ReportWriter()
    pipeline = OpinionPipeline(planner, retriever, summarizer, analyzer, reporter, settings)
    return pipeline



def main() -> None:
    parser = argparse.ArgumentParser(description="Run the public-opinion agent pipeline.")
    parser.add_argument("query", help="Target keyword / issue to analyze")
    parser.add_argument("--mock", action="store_true", help="Use deterministic mock LLM")
    parser.add_argument("--demo", action="store_true", help="Enable demo seed data for retrieval")
    parser.add_argument("--llm-denoise", action="store_true", help="Enable an extra LLM-based evidence denoiser after rule filtering")
    args = parser.parse_args()
    pipeline = build_pipeline(mock=args.mock, demo=args.demo, llm_denoise=args.llm_denoise)
    run = pipeline.run(args.query)
    print(json.dumps(run.to_dict(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
