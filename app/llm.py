from __future__ import annotations

import json
import re
from typing import Any, Dict, List

from .utils import safe_excerpt, tokenize, top_keywords


class BaseLLM:
    """Small wrapper layer so the rest of the project is provider-agnostic."""

    def available(self) -> bool:
        return False

    def generate_json(self, schema_name: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError

    def generate_text(self, task_name: str, payload: Dict[str, Any]) -> str:
        raise NotImplementedError


class DeepSeekLLM(BaseLLM):
    def __init__(self, api_key: str, base_url: str, model: str) -> None:
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self._client = None
        if api_key:
            from openai import OpenAI  # type: ignore

            self._client = OpenAI(api_key=api_key, base_url=base_url)

    def available(self) -> bool:
        return self._client is not None

    def _system_prompt(self, schema_name: str) -> str:
        prompts = {
            "research_plan": (
                "你是一个中文舆情情报规划助手。"
                "必须返回严格 JSON，字段名固定为：background_summary, expanded_keywords, negative_keywords, "
                "local_queries, search_queries, candidate_search_queries, ranked_search_queries, risk_dimensions, crawl_urls, analyst_notes。"
                "字段名保持英文，不要新增字段；所有字段值、解释文本、短语、备注必须使用简体中文。"
                "candidate_search_queries 应输出 12 到 20 条候选搜索词，每条尽量贴近真实事件检索。"
                "ranked_search_queries 应对候选词做去重、相关性排序和精简，只保留最值得实际检索的几条。"
                "search_queries 字段应与 ranked_search_queries 保持一致，便于兼容旧逻辑。"
            ),
            "evidence_summary": (
                "你是一个中文舆情证据总结助手。"
                "必须返回严格 JSON，字段名固定为：overview, themes, data_gaps, evidence_count。"
                "每个 theme 必须包含：name, description, evidence_ids, notable_quotes。"
                "字段名保持英文，不要新增字段；所有字段值、摘要、主题名称、主题描述、数据缺口、引用内容都必须使用简体中文。"
            ),
            "analyst_interpretation": (
                "你是一个中文舆情分析助手。"
                "必须返回严格 JSON，字段名固定为：risk_level, risk_score, narratives, recommendations, diagnostics。"
                "risk_level 只能是 low、medium、high 之一；其余字段值必须使用简体中文，不要输出英文段落。"
            ),
            "evidence_relevance": (
                "你是一个舆情证据去噪器。"
                "必须返回严格 JSON，字段名固定为：keep, confidence, reason。"
                "只有当证据与目标事件本身或其事实核验直接相关时，keep 才能为 true。"
                "对于泛科普、同名歧义、SEO 内容农场、色情内容、教程、弱相关侧话题，应判定为 false。"
                "字段名保持英文；reason 必须使用简体中文。"
            ),
        }
        return prompts[schema_name]

    def generate_json(self, schema_name: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if not self._client:
            raise RuntimeError("DeepSeek API key is missing. Set DEEPSEEK_API_KEY.")
        user_prompt = json.dumps(payload, ensure_ascii=False, indent=2)
        response = self._client.chat.completions.create(
            model=self.model,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": self._system_prompt(schema_name)},
                {"role": "user", "content": user_prompt},
            ],
            stream=False,
        )
        content = response.choices[0].message.content or "{}"
        return json.loads(content)

    def generate_text(self, task_name: str, payload: Dict[str, Any]) -> str:
        if not self._client:
            raise RuntimeError("DeepSeek API key is missing. Set DEEPSEEK_API_KEY.")
        response = self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": task_name},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False, indent=2)},
            ],
            stream=False,
        )
        return response.choices[0].message.content or ""


class MockLLM(BaseLLM):
    """Deterministic local fallback for demos and tests."""

    def available(self) -> bool:
        return True

    def generate_json(self, schema_name: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if schema_name == "research_plan":
            query = payload.get("query", "")
            keywords = list(dict.fromkeys(payload.get("seed_keywords", []) + self._expand(query)))
            subject = keywords[0] if keywords else query
            fact_terms = [term for term in keywords[1:] if len(term) >= 2][:6]
            candidates = []
            phrase_pool = [
                f"{subject} {' '.join(term for term in ['员工', '猝死'] if term in fact_terms)}".strip(),
                f"{subject} {' '.join(term for term in ['加班', '猝死'] if term in fact_terms)}".strip(),
                f"{subject} 猝死 官方回应",
                f"{subject} 猝死 时间线",
                f"{subject} 员工 猝死 原因",
                f"{subject} 加班 猝死 调查",
                query,
                f"{subject} {' '.join(fact_terms[:2])}".strip(),
                f"{subject} {' '.join(fact_terms[:3])}".strip(),
                f"{subject} 员工 过劳",
                f"{subject} 劳动 仲裁",
                f"{subject} 赔偿",
            ]
            seen = set()
            for phrase in phrase_pool:
                text = " ".join(part for part in phrase.split() if part).strip()
                if not text or text in seen:
                    continue
                seen.add(text)
                candidates.append(
                    {
                        "text": text,
                        "platform": None,
                        "freshness_days": 30,
                        "max_results": 8,
                        "site_filters": [],
                        "reason": f"围绕 {subject} 事件事实与回应检索真实外部证据",
                    }
                )
            ranked = candidates[:8]
            return {
                "background_summary": payload.get("background_summary", "暂无外部背景，先按关键词试探检索。"),
                "expanded_keywords": keywords[:12],
                "negative_keywords": ["广告", "小说", "游戏下载", "影视剪辑"],
                "local_queries": keywords[:6],
                "candidate_search_queries": candidates[:20],
                "ranked_search_queries": ranked,
                "search_queries": ranked,
                "risk_dimensions": ["情绪极化", "投诉/维权", "事实争议", "官方回应", "KOL放大", "跨平台扩散"],
                "crawl_urls": [],
                "analyst_notes": [
                    "先生成一批候选检索词，再做去重和优先级排序。",
                    "优先保留事实核验、官方回应、时间线相关 query。",
                ],
            }
        if schema_name == "evidence_summary":
            records = payload.get("records", [])
            top = top_keywords([f"{row.get('title','')} {row.get('content','')}" for row in records], limit=8)
            themes = []
            for entry in top[:4]:
                key = entry["keyword"]
                matched = [row for row in records if key in (row.get("title", "") + row.get("content", ""))][:4]
                if not matched:
                    continue
                themes.append(
                    {
                        "name": key,
                        "description": f"围绕“{key}”形成集中讨论，包含争议点、体验反馈和二次扩散。",
                        "evidence_ids": [row.get("record_id", "") for row in matched],
                        "notable_quotes": [safe_excerpt(row.get("content", ""), 60) for row in matched[:2]],
                    }
                )
            if not themes:
                themes = [
                    {
                        "name": "总体舆情",
                        "description": "样本量较少，当前仅能给出粗粒度舆情概览。",
                        "evidence_ids": [row.get("record_id", "") for row in records[:3]],
                        "notable_quotes": [safe_excerpt(row.get("content", ""), 60) for row in records[:2]],
                    }
                ]
            return {
                "overview": f"共整理 {len(records)} 条证据，讨论焦点集中在 {', '.join(item['name'] for item in themes[:3])}。",
                "themes": themes,
                "data_gaps": ["缺少评论层级数据", "缺少曝光量和转发链路"],
                "evidence_count": len(records),
            }
        if schema_name == "analyst_interpretation":
            metrics = payload.get("metrics", {})
            neg = metrics.get("sentiment_breakdown", {}).get("negative", 0)
            total = sum(metrics.get("sentiment_breakdown", {}).values()) or 1
            risk_score = min(100.0, round(30 + 70 * neg / total, 2))
            risk_level = "high" if risk_score >= 70 else "medium" if risk_score >= 45 else "low"
            return {
                "risk_level": risk_level,
                "risk_score": risk_score,
                "narratives": [
                    "负面声量是否持续上升，是当前首要监测点。",
                    "如果多个平台同时出现相似表达，需要排查是否有搬运或集中放大。",
                ],
                "recommendations": [
                    "优先补抓高互动原帖、评论区与官方回应。",
                    "按平台拆分看情绪差异，避免被单一平台情绪误导。",
                ],
                "diagnostics": [
                    "当前解释基于 mock 模式和有限样本。",
                ],
            }
        if schema_name == "evidence_relevance":
            query = payload.get("query", "")
            title = payload.get("title", "")
            content = payload.get("content", "")
            text = f"{title} {content}"
            reject_markers = ["黑料不打烊", "口交", "自慰", "教程", "百科", "刷赞", "粉丝购买"]
            if any(marker in text for marker in reject_markers):
                return {"keep": False, "confidence": 0.98, "reason": "命中明显噪声或垃圾站特征。"}
            query_terms = [term for term in tokenize(query) if len(term) >= 2]
            strong_markers = [marker for marker in ["员工", "加班", "官方回应", "时间线", "调查"] if marker in query]
            hits = sum(term in text for term in query_terms[:6])
            strong_hits = sum(marker in text for marker in strong_markers)
            return {
                "keep": hits >= 2 and (not strong_markers or strong_hits >= 1),
                "confidence": 0.88 if hits >= 2 and (not strong_markers or strong_hits >= 1) else 0.28,
                "reason": "命中多个事件关键词且保留了事件事实要素。" if hits >= 2 and (not strong_markers or strong_hits >= 1) else "更像泛话题或弱相关内容，缺少事件事实要素。",
            }
        raise ValueError(f"Unsupported schema: {schema_name}")

    def generate_text(self, task_name: str, payload: Dict[str, Any]) -> str:
        if task_name == "markdown_report":
            return "mock report"
        return json.dumps(payload, ensure_ascii=False, indent=2)

    @staticmethod
    def _expand(text: str) -> List[str]:
        seed = tokenize(text)
        manual = []
        if re.search(r"危机|风波|翻车|争议|投诉|维权|负面", text):
            manual.extend(["官方回应", "热搜", "评论区", "测评", "维权", "曝光"])
        if re.search(r"品牌|产品|公司|门店", text):
            manual.extend(["质量", "售后", "口碑", "体验", "价格"])
        if re.search(r"食品|饮料|咖啡|奶茶|添加剂", text):
            manual.extend(["配料表", "安全", "过敏", "检测", "健康"])
        return list(dict.fromkeys(seed + manual))
