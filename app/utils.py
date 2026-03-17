from __future__ import annotations

import hashlib
import json
import math
import re
from urllib.parse import urlparse
from collections import Counter
from pathlib import Path
from typing import Iterable, List, Sequence

from .schemas import EvidenceRecord


STOPWORDS = {
    "的", "了", "和", "是", "在", "也", "就", "都", "而", "及", "与", "着", "或", "一个", "我们",
    "你们", "他们", "她们", "是否", "以及", "这个", "那个", "因为", "所以", "如果", "然后", "就是",
    "还是", "已经", "没有", "不是", "真的", "非常", "比较", "可以", "需要", "进行", "通过", "对于",
    "what", "when", "where", "with", "this", "that", "from", "your", "have", "been", "into", "about",
}

INCIDENT_TERMS = [
    "猝死", "身亡", "死亡", "跳楼", "工伤", "裁员", "讨薪", "维权", "举报", "投诉",
    "风波", "争议", "事故", "爆炸", "塌方", "中毒", "造假", "处罚", "通报", "回应",
]
MODIFIER_TERMS = [
    "员工", "加班", "官方回应", "回应", "知情人", "时间线", "劳动", "劳动仲裁", "过劳",
    "赔偿", "调查", "工位", "工厂", "外包", "HR", "离职",
]
NOISE_HOST_KEYWORDS = [
    "wikipedia.org", "baike.baidu.com", "jingyan.baidu.com", "csdn.net", "aliyun.com",
    "cloudfront.net", "sqozmxk", "uceyrhe", "mjnfdom", "tqocgojf", "tyrjchlk",
]
NOISE_TEXT_KEYWORDS = [
    "黑料不打烊", "必撸", "口交", "自慰", "女优", "刷赞", "粉丝购买", "入驻渠道",
    "怎么发视频", "创作者中心", "教程", "百科", "维基百科", "广告投放",
]
BOILERPLATE_MARKERS = [
    "首页", "登录", "注册", "用户登录", "企业登录", "查看更多", "分类浏览", "个人中心",
    "返回顶部", "下载app", "app下载", "联系我们", "关于我们", "隐私政策", "服务协议",
]


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path



def load_jsonl(path: Path) -> List[dict]:
    if not path.exists():
        return []
    rows: List[dict] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows



def save_jsonl(path: Path, rows: Iterable[dict]) -> None:
    ensure_dir(path.parent)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")



def save_json(path: Path, payload: dict) -> None:
    ensure_dir(path.parent)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")



def save_text(path: Path, text: str) -> None:
    ensure_dir(path.parent)
    path.write_text(text, encoding="utf-8")



def slugify(text: str, limit: int = 36) -> str:
    cleaned = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "-", text).strip("-")
    return cleaned[:limit] or "task"



def tokenize(text: str) -> List[str]:
    text = (text or "").lower()
    latin = re.findall(r"[a-z0-9]{2,}", text)
    chinese = []
    stripped = re.sub(r"\s+", "", text)
    for idx in range(len(stripped) - 1):
        pair = stripped[idx : idx + 2]
        if re.fullmatch(r"[\u4e00-\u9fff]{2}", pair):
            chinese.append(pair)
    single_chars = [ch for ch in stripped if re.fullmatch(r"[\u4e00-\u9fff]", ch)]
    tokens = latin + chinese + single_chars
    return [token for token in tokens if token and token not in STOPWORDS]


def extract_subject_term(text: str) -> str:
    text = re.sub(r"\s+", "", text or "")
    for marker in INCIDENT_TERMS:
        if marker not in text:
            continue
        prefix = text.split(marker, 1)[0]
        changed = True
        while changed and prefix:
            changed = False
            for suffix in MODIFIER_TERMS + ["事件", "公司", "集团", "品牌", "风波", "争议"]:
                if prefix.endswith(suffix):
                    prefix = prefix[: -len(suffix)]
                    changed = True
        if 2 <= len(prefix) <= 12:
            return prefix
    for candidate in re.findall(r"[\u4e00-\u9fffA-Za-z0-9]{2,12}", text):
        if candidate not in INCIDENT_TERMS and candidate not in MODIFIER_TERMS:
            return candidate
    return ""


def extract_meaningful_query_terms(text: str) -> List[str]:
    text = re.sub(r"\s+", "", text or "")
    terms: List[str] = []
    subject = extract_subject_term(text)
    if subject:
        terms.append(subject)
    for term in INCIDENT_TERMS + MODIFIER_TERMS:
        if term in text:
            terms.append(term)
    if text and text not in terms:
        terms.append(text)
    return list(dict.fromkeys(term for term in terms if len(term.strip()) >= 2))


def hostname_from_url(url: str) -> str:
    try:
        return urlparse(url).netloc.lower()
    except ValueError:
        return ""



def top_keywords(texts: Sequence[str], limit: int = 20) -> List[dict]:
    counter = Counter()
    for text in texts:
        counter.update(tokenize(text))
    results = []
    for token, freq in counter.most_common(limit):
        if len(token) == 1 and re.fullmatch(r"[\u4e00-\u9fff]", token):
            continue
        results.append({"keyword": token, "count": freq})
    return results



def hashed_vector(text: str, dim: int = 768) -> List[float]:
    values = [0.0] * dim
    tokens = tokenize(text)
    if not tokens:
        return values
    for token in tokens:
        digest = hashlib.md5(token.encode("utf-8")).hexdigest()
        slot = int(digest, 16) % dim
        values[slot] += 1.0
    norm = math.sqrt(sum(value * value for value in values)) or 1.0
    return [value / norm for value in values]



def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    if not vec_a or not vec_b:
        return 0.0
    return sum(a * b for a, b in zip(vec_a, vec_b))



def dedupe_records(records: Sequence[EvidenceRecord]) -> List[EvidenceRecord]:
    seen = set()
    unique: List[EvidenceRecord] = []
    for record in records:
        key = record.url or (record.title + record.short_text(120))
        if key in seen:
            continue
        seen.add(key)
        unique.append(record)
    return unique



def safe_excerpt(text: str, limit: int = 100) -> str:
    text = re.sub(r"\s+", " ", (text or "")).strip()
    return text[:limit] + ("..." if len(text) > limit else "")



def records_from_dicts(rows: Sequence[dict]) -> List[EvidenceRecord]:
    records: List[EvidenceRecord] = []
    for idx, row in enumerate(rows, start=1):
        record = EvidenceRecord(
            record_id=row.get("record_id") or f"rec-{idx}",
            source=row.get("source", "manual"),
            platform=row.get("platform"),
            title=row.get("title", ""),
            content=row.get("content", row.get("snippet", "")),
            url=row.get("url", ""),
            snippet=row.get("snippet", ""),
            author=row.get("author", ""),
            published_at=row.get("published_at", ""),
            evidence_type=row.get("evidence_type", "manual"),
            engagement=row.get("engagement", {}) or {},
            keywords=row.get("keywords", []) or [],
            metadata=row.get("metadata", {}) or {},
            vector=row.get("vector", []) or [],
        )
        records.append(record)
    return records
