from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Iterable, List

from .schemas import AnalysisResult, EvidenceRecord
from .utils import records_from_dicts, save_jsonl


class SkillInvocationError(RuntimeError):
    pass


class CrawlerSkillTool:
    def __init__(self, skill_dir: Path, timeout_seconds: int = 30) -> None:
        self.script = skill_dir / "scripts" / "crawl_url.py"
        self.timeout_seconds = timeout_seconds
        if not self.script.exists():
            raise FileNotFoundError(f"Crawler script not found: {self.script}")

    def crawl(self, url: str, platform_hint: str = "", title_hint: str = "", prefer_selenium: bool = True) -> EvidenceRecord:
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_path = Path(tmp_dir) / "crawl.json"
            cmd = [
                sys.executable,
                str(self.script),
                "--url",
                url,
                "--platform",
                platform_hint,
                "--title-hint",
                title_hint,
                "--output",
                str(output_path),
            ]
            if prefer_selenium:
                cmd.append("--prefer-selenium")
            try:
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=self.timeout_seconds,
                )
            except subprocess.TimeoutExpired as exc:
                raise SkillInvocationError(
                    f"[crawl_url] error: timed_out_after_{self.timeout_seconds}s url={url}"
                ) from exc
            if result.returncode != 0:
                raise SkillInvocationError(result.stderr or result.stdout or "Crawler skill failed")
            payload = json.loads(output_path.read_text(encoding="utf-8"))
        return records_from_dicts([payload])[0]

    def batch_crawl(self, items: Iterable[EvidenceRecord], limit: int = 5) -> List[EvidenceRecord]:
        crawled: List[EvidenceRecord] = []
        for record in list(items)[:limit]:
            if not record.url:
                continue
            try:
                crawled.append(self.crawl(record.url, platform_hint=record.platform or record.source, title_hint=record.title))
            except SkillInvocationError:
                continue
        return crawled


class OpinionAnalysisSkillTool:
    def __init__(self, skill_dir: Path) -> None:
        self.script = skill_dir / "scripts" / "analyze_records.py"
        if not self.script.exists():
            raise FileNotFoundError(f"Analyzer script not found: {self.script}")

    def analyze(self, records: List[EvidenceRecord], output_dir: Path) -> dict:
        input_path = output_dir / "analysis_input.jsonl"
        output_path = output_dir / "analysis_metrics.json"
        save_jsonl(input_path, [record.to_dict() for record in records])
        cmd = [
            sys.executable,
            str(self.script),
            "--input",
            str(input_path),
            "--output",
            str(output_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise SkillInvocationError(result.stderr or result.stdout or "Analysis skill failed")
        return json.loads(output_path.read_text(encoding="utf-8"))
