#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from crawl_url import crawl



def load_rows(path: Path):
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows



def main() -> None:
    parser = argparse.ArgumentParser(description="Batch crawl URL rows from JSONL.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--prefer-selenium", action="store_true")
    args = parser.parse_args()

    rows = load_rows(Path(args.input))
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        for row in rows:
            result = crawl(
                url=row["url"],
                platform=row.get("platform", ""),
                title_hint=row.get("title", ""),
                prefer_selenium=args.prefer_selenium,
                wait_for_selector=row.get("wait_for_selector", ""),
                css_target=row.get("css_target", ""),
            )
            handle.write(json.dumps(asdict(result), ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
