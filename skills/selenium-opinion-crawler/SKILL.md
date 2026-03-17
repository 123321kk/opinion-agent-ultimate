---
name: selenium-opinion-crawler
description: browser-based page capture and text extraction for public-opinion research. use when chatgpt needs a controllable crawler for authorized web pages, dynamic sites, javascript-rendered pages, or selective extraction from a list of urls. especially useful for selenium-based fetching, waiting for page stability, collecting title/body/meta fields, and normalizing results into json records for downstream retrieval or analysis.
---

# Selenium Opinion Crawler

Use this skill to fetch and normalize page content from authorized URLs for a public-opinion pipeline.

## Quick start

Prefer `scripts/crawl_url.py` for single-page extraction.

```bash
python scripts/crawl_url.py --url "https://example.com/post/123" --output ./crawl.json
```

Use `scripts/batch_crawl.py` when a previous step has already produced a URL list.

```bash
python scripts/batch_crawl.py --input ./urls.jsonl --output ./batch.jsonl
```

## Workflow

1. Verify the page is allowed to be fetched in your workflow.
2. Decide whether to use the generic extractor or pass selectors.
3. Run the crawler script.
4. Inspect diagnostics in the output record.
5. Pass normalized JSON to the retriever or analyzer.

## Capabilities

### 1. Generic extraction

`crawl_url.py` collects:
- title
- normalized body text
- author / publish time when discoverable
- page url
- extraction method and errors

### 2. Dynamic-page fetching

Use `--prefer-selenium` when the page relies on client-side rendering or protected DOM timing.

```bash
python scripts/crawl_url.py \
  --url "https://example.com/post/123" \
  --prefer-selenium \
  --wait-for-selector ".post-content" \
  --output ./crawl.json
```

### 3. Selector-guided extraction

Use `--css-target`, `--css-title`, and `--css-author` to constrain extraction when a platform has known DOM anchors.

### 4. Batch mode

`batch_crawl.py` reads JSONL rows containing `url`, `platform`, and optional selector hints.

## Guardrails

- Use only on authorized or otherwise allowed targets.
- Prefer summary/search results first; crawl detail pages only when needed.
- Record diagnostics instead of silently hiding extraction failures.
- Use explicit waits only. Do not mix implicit and explicit waits.
- Keep browser sessions short-lived and deterministic.

## Resources

- `scripts/crawl_url.py`: single-URL browser/HTTP crawler.
- `scripts/batch_crawl.py`: simple batch wrapper.
- `references/selectors_cookbook.md`: examples of selector strategies and fallback order.
