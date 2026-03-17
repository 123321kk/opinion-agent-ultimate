from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List


def _load_dotenv(dotenv_path: Path) -> None:
    if not dotenv_path.exists():
        return
    try:
        content = dotenv_path.read_text(encoding="utf-8")
    except OSError:
        return
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            continue
        if (value.startswith('"') and value.endswith('"')) or (value.startswith("'") and value.endswith("'")):
            value = value[1:-1]
        if key not in os.environ:
            os.environ[key] = value


@dataclass(slots=True)
class Settings:
    project_root: Path
    deepseek_api_key: str = field(default_factory=lambda: os.getenv("DEEPSEEK_API_KEY", ""))
    deepseek_base_url: str = field(default_factory=lambda: os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"))
    deepseek_model: str = field(default_factory=lambda: os.getenv("DEEPSEEK_MODEL", "deepseek-chat"))
    search_backend: str = field(default_factory=lambda: os.getenv("SEARCH_BACKEND", "manual"))
    serpapi_key: str = field(default_factory=lambda: os.getenv("SERPAPI_API_KEY", ""))
    ddgs_region: str = field(default_factory=lambda: os.getenv("DDGS_REGION", "cn-zh"))
    ddgs_timeout_seconds: int = field(default_factory=lambda: int(os.getenv("DDGS_TIMEOUT_SECONDS", "10")))
    vector_backend: str = field(default_factory=lambda: os.getenv("VECTOR_BACKEND", "local-hash"))
    local_vector_dim: int = field(default_factory=lambda: int(os.getenv("LOCAL_VECTOR_DIM", "768")))
    crawl_limit: int = field(default_factory=lambda: int(os.getenv("CRAWL_LIMIT", "5")))
    crawler_timeout_seconds: int = field(default_factory=lambda: int(os.getenv("CRAWLER_TIMEOUT_SECONDS", "30")))
    planner_probe_limit: int = field(default_factory=lambda: int(os.getenv("PLANNER_PROBE_LIMIT", "2")))
    enable_llm_denoise: bool = field(default_factory=lambda: os.getenv("ENABLE_LLM_DENOISE", "").lower() in {"1", "true", "yes", "on"})
    output_dir: Path = field(init=False)
    data_dir: Path = field(init=False)
    skills_dir: Path = field(init=False)
    allowed_domains: List[str] = field(
        default_factory=lambda: [
            "xiaohongshu.com",
            "douyin.com",
            "bilibili.com",
            "tieba.baidu.com",
            "toutiao.com",
            "kuaishou.com",
            "weibo.com",
            "zhihu.com",
        ]
    )

    def __post_init__(self) -> None:
        self.output_dir = self.project_root / "outputs"
        self.data_dir = self.project_root / "data"
        self.skills_dir = self.project_root / "skills"
        self.output_dir.mkdir(parents=True, exist_ok=True)



def load_settings(project_root: Path | None = None) -> Settings:
    root = project_root or Path(__file__).resolve().parents[1]
    _load_dotenv(root / ".env")
    return Settings(project_root=root)
