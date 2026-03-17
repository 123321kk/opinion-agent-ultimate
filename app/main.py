from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel

from .cli import build_pipeline

app = FastAPI(title="Opinion Agent Ultimate", version="0.1.0")


class AnalyzeRequest(BaseModel):
    query: str
    mock: bool = True
    demo: bool = False


@app.post("/analyze")
def analyze(request: AnalyzeRequest):
    pipeline = build_pipeline(mock=request.mock, demo=request.demo)
    run = pipeline.run(request.query)
    return run.to_dict()
