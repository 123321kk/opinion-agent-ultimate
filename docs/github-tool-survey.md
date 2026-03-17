# GitHub tool survey for the public-opinion agent

This file records practical candidates discovered during the design pass.

## 1. Browser / crawling

| Repo | Role | Adopt? | Notes |
|---|---|---:|---|
| https://github.com/SeleniumHQ/selenium | deterministic browser automation | yes | safest low-level base if you want explicit control |
| https://github.com/SeleniumHQ/docker-selenium | scalable Selenium Grid | yes | use when parallel crawling or remote browsers are needed |
| https://github.com/browser-use/browser-use | agentic browser automation | optional | good for experimentation, heavier than plain Selenium |
| https://github.com/unclecode/crawl4ai | LLM-friendly crawling and extraction | optional | useful as a content extraction layer |
| https://github.com/scrapy-plugins/scrapy-playwright | large-scale crawling with browser rendering | optional | stronger for batch crawling than ad-hoc browser scripts |
| https://github.com/microsoft/playwright-mcp | MCP browser server | optional | excellent if your stack is MCP-native |
| https://github.com/jina-ai/reader | URL to markdown/text | yes | great supplement when you mainly need clean readable text |
| https://github.com/firecrawl/firecrawl | managed-style web extraction | cautious | powerful, but self-hosted maturity/licensing needs review |

## 2. Orchestration / deep research

| Repo | Role | Adopt? | Notes |
|---|---|---:|---|
| https://github.com/langchain-ai/langgraph | workflow orchestration | yes | strong fit for planner-retriever-summarizer-analyzer graph |
| https://github.com/langchain-ai/open_deep_research | reference architecture | yes | directly relevant for plan-search-report loops |

## 3. Retrieval / vector

| Repo | Role | Adopt? | Notes |
|---|---|---:|---|
| https://github.com/qdrant/qdrant | production vector DB | yes | strong filtering and local/cloud migration path |
| https://github.com/milvus-io/milvus | large-scale vector DB | optional | use when you need larger distributed retrieval |
| https://github.com/UKPLab/sentence-transformers | embeddings / rerankers | yes | solid default embedding layer |
| https://github.com/deepset-ai/haystack | end-to-end RAG framework | optional | use if you want more batteries included |

## 4. Analysis / metrics

| Repo | Role | Adopt? | Notes |
|---|---|---:|---|
| https://github.com/MaartenGr/BERTopic | topic modeling | yes | good for discoverable themes and dynamic topics |
| https://github.com/hiDaDeng/cntext | Chinese text analysis | yes | better maintained path than cnsenti |
| https://github.com/isnowfy/snownlp | lightweight Chinese NLP | optional | easy baseline sentiment/keywords |
| https://github.com/PaddlePaddle/PaddleNLP | Chinese classification models | optional | stronger model-based Chinese NLP |
| https://github.com/deepcharles/ruptures | change-point detection | yes | useful for burst detection |
| https://github.com/facebook/prophet | time-series forecast baseline | optional | useful when you want baseline volume forecasts |

## 5. LLM gateway / provider abstraction

| Repo | Role | Adopt? | Notes |
|---|---|---:|---|
| https://github.com/BerriAI/litellm | unified LLM gateway | yes | good when you later need multi-model routing |

## Recommended first stack

For a first serious version:

- Orchestration: LangGraph or this repo's plain modular host
- Planner / Summarizer / Analyst interpretation: DeepSeek via OpenAI-compatible SDK
- Local search: local hash vector store now, Qdrant later
- Search provider: DDGS for prototype, SerpAPI for managed search
- Detail extraction: Selenium skill + Jina Reader fallback
- Metrics: deterministic analysis skill now, BERTopic / cntext / ruptures later
