from __future__ import annotations

from pathlib import Path
import unittest
from unittest.mock import patch
import subprocess

from app.cli import build_pipeline
from app.planner import KeywordPlanner
from app.llm import MockLLM
from app.retriever import HybridRetriever
from app.schemas import EvidenceRecord
from app.settings import load_settings
from app.skill_tools import CrawlerSkillTool, SkillInvocationError


class SmokeTest(unittest.TestCase):
    def test_pipeline_runs(self) -> None:
        pipeline = build_pipeline(mock=True)
        run = pipeline.run("星海咖啡 添加剂 风波")
        output_dir = Path(run.output_dir)
        self.assertTrue((output_dir / "report.md").exists())
        self.assertGreater(len(run.records), 0)
        self.assertIn(run.analysis.risk_level, {"low", "medium", "high"})

    def test_real_mode_does_not_use_manual_seed(self) -> None:
        pipeline = build_pipeline(mock=False, demo=False)
        run = pipeline.run("openclaw安全风波")
        self.assertEqual(run.records, [])
        self.assertTrue(any("未检索到真实外部证据" in notice for notice in run.notices))

    def test_event_query_uses_fact_focused_search_templates(self) -> None:
        settings = load_settings()
        planner = KeywordPlanner(llm=MockLLM(), settings=settings, search_provider=None)
        plan = planner.plan("华为加班员工猝死")
        texts = [item.text for item in plan.search_queries]
        self.assertIn("华为 员工 猝死", texts)
        self.assertTrue(any("华为" in text and "猝死" in text for text in texts))
        self.assertTrue(all(item.platform is None for item in plan.search_queries))
        self.assertFalse(any("小红书" in text or "抖音" in text for text in texts))

    def test_retriever_filters_noise_search_results_and_boilerplate_crawls(self) -> None:
        settings = load_settings()
        planner = KeywordPlanner(llm=MockLLM(), settings=settings, search_provider=None)
        plan = planner.plan("华为加班员工猝死")
        retriever = HybridRetriever(vector_store=None, search_provider=None, crawler_tool=None, settings=settings)
        good_record = EvidenceRecord(
            record_id="good",
            source="ddgs",
            platform=None,
            title="华为员工猝死事件最新回应",
            content="华为员工猝死事件引发讨论，官方回应称正在配合调查。",
            url="https://example.com/huawei-response",
            snippet="华为员工猝死事件引发讨论",
            evidence_type="search_snippet",
        )
        bad_record = EvidenceRecord(
            record_id="bad",
            source="ddgs",
            platform="抖音",
            title="黑料不打烊",
            content="抖音热瓜 高颜值女神 口交 自拍",
            url="https://wiki.tqocgojf.cc/tag/女明星/",
            snippet="黑料不打烊",
            evidence_type="search_snippet",
        )
        bad_crawl = EvidenceRecord(
            record_id="crawl-bad",
            source="selenium-crawler",
            platform=None,
            title="栏目页",
            content="首页 登录 注册 用户登录 企业登录 查看更多 分类浏览 个人中心 返回顶部 下载App 联系我们 隐私政策 服务协议",
            url="https://example.com/nav",
            evidence_type="crawl_detail",
        )
        self.assertTrue(retriever._keep_search_record(good_record, plan))
        self.assertFalse(retriever._keep_search_record(bad_record, plan))
        self.assertFalse(retriever._is_useful_crawl_record(bad_crawl, plan))

    def test_llm_denoiser_can_reject_residual_noise(self) -> None:
        settings = load_settings()
        planner = KeywordPlanner(llm=MockLLM(), settings=settings, search_provider=None)
        plan = planner.plan("华为加班员工猝死")
        retriever = HybridRetriever(
            vector_store=None,
            search_provider=None,
            crawler_tool=None,
            settings=settings,
            llm=MockLLM(),
            enable_llm_denoise=True,
        )
        noisy_record = EvidenceRecord(
            record_id="residual-noise",
            source="ddgs",
            platform=None,
            title="华为高管去世敲响警钟!医生提醒：猝死有征兆，预防大于治疗",
            content="这是一篇泛健康提醒文章，主要讲猝死预防和心血管风险，并没有提供具体事故信息。",
            url="https://example.com/health-warning",
            snippet="医生提醒：猝死有征兆",
            evidence_type="search_snippet",
        )
        self.assertFalse(retriever._llm_keep_record(noisy_record, plan))

    def test_crawler_timeout_raises_clear_error(self) -> None:
        settings = load_settings()
        crawler = CrawlerSkillTool(
            settings.skills_dir / "selenium-opinion-crawler",
            timeout_seconds=1,
        )
        with patch("app.skill_tools.subprocess.run", side_effect=subprocess.TimeoutExpired(cmd=["crawl"], timeout=1)):
            with self.assertRaises(SkillInvocationError) as ctx:
                crawler.crawl("https://example.com/slow")
        self.assertIn("timed_out_after_1s", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
