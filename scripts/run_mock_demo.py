#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.cli import build_pipeline


if __name__ == "__main__":
    pipeline = build_pipeline(mock=True)
    run = pipeline.run("星海咖啡 添加剂 风波")
    print(run.output_dir)
