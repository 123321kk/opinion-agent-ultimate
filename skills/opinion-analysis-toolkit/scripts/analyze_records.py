#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List


POSITIVE_WORDS = {"好", "喜欢", "满意", "推荐", "靠谱", "值得", "改善", "清晰", "真实", "放心", "支持"}
NEGATIVE_WORDS = {"差", "投诉", "维权", "翻车", "失望", "恶心", "坑人", "崩", "避雷", "有毒", "愤怒", "欺骗", "失真"}
STOPWORDS = {"的", "了", "和", "是", "在", "也", "就", "都", "而", "及", "与", "一个", "我们", "你们", "他们", "这个", "那个", "因为", "所以", "已经", "还是", "非常"}
TOPIC_RULES = {
    "official-response": ["回应", "声明", "官方", "辟谣", "澄清", "通报"],
    "complaint-rights": ["投诉", "维权", "客服", "退款", "赔偿", "举报"],
    "product-quality": ["质量", "配料", "添加剂", "安全", "成分", "检测", "过敏"],
    "price-experience": ["价格", "涨价", "口感", "服务", "门店", "体验", "排队"],
    "amplification": ["热搜", "博主", "测评", "转发", "爆料", "媒体", "搬运"],
}



def load_rows(path: Path) -> List[dict]:
    rows: List[dict] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows



def tokenize(text: str) -> List[str]:
    text = (text or "").lower()
    latin = re.findall(r"[a-z0-9]{2,}", text)
    stripped = re.sub(r"\s+", "", text)
    chinese_bigrams = []
    for idx in range(len(stripped) - 1):
        token = stripped[idx : idx + 2]
        if re.fullmatch(r"[\u4e00-\u9fff]{2}", token):
            chinese_bigrams.append(token)
    singles = [ch for ch in stripped if re.fullmatch(r"[\u4e00-\u9fff]", ch)]
    tokens = latin + chinese_bigrams + singles
    return [token for token in tokens if token and token not in STOPWORDS]



def keyword_frequency(rows: List[dict], limit: int = 20) -> List[dict]:
    counter = Counter()
    for row in rows:
        counter.update(tokenize(f"{row.get('title', '')} {row.get('content', '')}"))
    output = []
    for token, count in counter.most_common(limit):
        if len(token) == 1 and re.fullmatch(r"[\u4e00-\u9fff]", token):
            continue
        output.append({"keyword": token, "count": count})
    return output



def detect_sentiment(text: str) -> str:
    pos = sum(word in text for word in POSITIVE_WORDS)
    neg = sum(word in text for word in NEGATIVE_WORDS)
    if neg > pos:
        return "negative"
    if pos > neg:
        return "positive"
    return "neutral"



def topic_for_text(text: str) -> str:
    scores = {}
    for topic, keywords in TOPIC_RULES.items():
        scores[topic] = sum(keyword in text for keyword in keywords)
    best_topic = max(scores, key=scores.get)
    return best_topic if scores[best_topic] > 0 else "other"



def parse_date(text: str) -> str:
    if not text:
        return "unknown"
    text = text.strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return datetime.strptime(text[:19], fmt).date().isoformat()
        except Exception:
            continue
    matched = re.search(r"(20\d{2}-\d{2}-\d{2})", text)
    return matched.group(1) if matched else "unknown"



def burst_points(timeline: Dict[str, int]) -> List[dict]:
    ordered = [(day, timeline[day]) for day in sorted(timeline) if day != "unknown"]
    if len(ordered) < 3:
        return []
    values = [value for _, value in ordered]
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / len(values)
    std = math.sqrt(variance)
    bursts = []
    threshold = mean + 1.5 * std
    for day, value in ordered:
        if value > threshold and value >= 2:
            bursts.append({"date": day, "count": value, "threshold": round(threshold, 2)})
    return bursts



def controversy_score(sentiment_breakdown: Dict[str, int]) -> float:
    positive = sentiment_breakdown.get("positive", 0)
    negative = sentiment_breakdown.get("negative", 0)
    total = sum(sentiment_breakdown.values()) or 1
    return 1.0 - abs(positive - negative) / total



def source_concentration(counter: Dict[str, int]) -> float:
    total = sum(counter.values()) or 1
    return sum((value / total) ** 2 for value in counter.values())



def analyze(rows: List[dict]) -> dict:
    sentiment = Counter()
    source = Counter()
    platform = Counter()
    timeline = Counter()
    topic_map = defaultdict(list)

    for row in rows:
        text = f"{row.get('title', '')} {row.get('content', '')}"
        label = detect_sentiment(text)
        sentiment[label] += 1
        source[row.get("source", "unknown")] += 1
        platform[row.get("platform") or row.get("source", "unknown")] += 1
        timeline[parse_date(row.get("published_at", ""))] += 1
        topic = topic_for_text(text)
        topic_map[topic].append(row.get("record_id"))

    total = len(rows) or 1
    neg_ratio = sentiment.get("negative", 0) / total
    cross_platform = min(len([key for key in platform if key != "unknown"]) / 5, 1.0)
    bursts = burst_points(dict(timeline))
    burst_factor = 1.0 if bursts else 0.0
    controversy = controversy_score(dict(sentiment))
    concentration = source_concentration(dict(source))
    risk_score = round(100 * (0.45 * neg_ratio + 0.2 * cross_platform + 0.15 * burst_factor + 0.1 * controversy + 0.1 * concentration), 2)
    risk_level = "high" if risk_score >= 70 else "medium" if risk_score >= 45 else "low"

    topic_clusters = []
    for topic, ids in sorted(topic_map.items(), key=lambda item: len(item[1]), reverse=True):
        topic_clusters.append({"topic": topic, "count": len(ids), "evidence_ids": ids[:10]})

    diagnostics = []
    if not bursts:
        diagnostics.append("no_burst_detected")
    if timeline.get("unknown"):
        diagnostics.append("missing_publish_time")

    return {
        "risk_level": risk_level,
        "risk_score": risk_score,
        "sentiment_breakdown": dict(sentiment),
        "source_breakdown": dict(source),
        "platform_breakdown": dict(platform),
        "keyword_frequency": keyword_frequency(rows, limit=20),
        "topic_clusters": topic_clusters,
        "timeline": dict(timeline),
        "burst_points": bursts,
        "diagnostics": diagnostics,
    }



def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze normalized public-opinion records.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    rows = load_rows(Path(args.input))
    result = analyze(rows)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
