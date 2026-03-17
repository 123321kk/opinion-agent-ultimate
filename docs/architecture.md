# Architecture

## Goal

Build a modular public-opinion agent with clear boundaries between planning, retrieval, summarization, and analysis.

## Runtime graph

1. **Planner**
   - expands keywords
   - performs light background probe
   - decides local queries and online queries
2. **Retriever**
   - searches local vector store
   - calls search provider for fresh snippets
   - calls Selenium crawler skill on selected URLs
3. **Summarizer**
   - compresses evidence into themes and data gaps
4. **Analyzer**
   - calls deterministic metrics skill
   - lets the LLM interpret the metrics
5. **Report Writer**
   - writes `run.json` and `report.md`

## Why this split

- The **LLM** is not limited to extraction; it now does planning, evidence compression, and interpretation.
- The **crawler** is isolated as a replaceable tool/skill.
- The **analysis layer** is deterministic first and LLM second, which makes auditing easier.
- The **retriever** is dual-path: local memory + fresh online data.

## Tool invocation boundary

The host app uses subprocess calls to the skill scripts:

- `skills/selenium-opinion-crawler/scripts/crawl_url.py`
- `skills/opinion-analysis-toolkit/scripts/analyze_records.py`

This keeps the skills reusable outside the host project.
