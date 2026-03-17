---
name: opinion-analysis-toolkit
description: deterministic public-opinion metrics and feature extraction for normalized post records. use when chatgpt needs reusable analysis tools for sentiment counts, source and platform distribution, keyword frequency, topic grouping, timeline aggregation, or burst detection on json/jsonl evidence collected from social platforms.
---

# Opinion Analysis Toolkit

Use this skill to compute reproducible metrics from normalized evidence records before asking an LLM to interpret them.

## Quick start

```bash
python scripts/analyze_records.py --input ./records.jsonl --output ./metrics.json
```

## Workflow

1. Prepare normalized JSON or JSONL rows with `title`, `content`, `source`, `platform`, and `published_at` when available.
2. Run the analyzer script.
3. Read the metrics JSON.
4. Let an LLM interpret the metrics into a report.

## Metrics produced

- sentiment breakdown
- source breakdown
- platform breakdown
- keyword frequency
- rule-based topic clusters
- daily timeline counts
- simple burst points
- risk score and risk level

## Guardrails

- Treat the built-in lexicon as a baseline, not ground truth.
- Keep deterministic metrics separate from LLM interpretation.
- Preserve raw counts in the output so later steps can audit the report.

## Resources

- `scripts/analyze_records.py`: compute metrics from JSON/JSONL records.
- `references/metrics_reference.md`: definitions of the core metrics and formulas.
