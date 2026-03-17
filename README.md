# Opinion Agent Ultimate

这是按你新要求重构后的版本：

- **Planner**：不是只做结构化提取，而是先做轻量背景摸底、关键词扩展、风险维度规划。
- **Retriever**：双路检索，本地向量检索 + 在线搜索/抓取。
- **Summarizer**：把证据压缩成可复用的主题摘要。
- **Analyzer**：先调用 deterministic skill 做统计，再让 LLM 做解释。
- **Crawler Skill**：Selenium 抓取器被拆成独立 skill。
- **Analysis Skill**：舆情指标计算也被拆成独立 skill。

## 1. 目录结构

```text
opinion-agent-ultimate/
├── app/                              # 宿主工程
│   ├── planner.py
│   ├── retriever.py
│   ├── summarizer.py
│   ├── analyzer.py
│   ├── pipeline.py
│   ├── llm.py
│   ├── skill_tools.py
│   └── main.py
├── skills/
│   ├── selenium-opinion-crawler/     # Skill 1：浏览器抓取
│   └── opinion-analysis-toolkit/     # Skill 2：舆情指标分析
├── data/                             # 样本数据 / 本地索引
├── docs/                             # 架构和 GitHub 工具调研
├── scripts/
└── outputs/
```

## 2. 运行逻辑

### Step A. Planner

输入一个主题，例如：

```bash
星海咖啡 添加剂 风波
```

Planner 会：

1. 先做少量背景探测（如果接了 search provider）
2. 扩展关键词
3. 生成本地查询集合
4. 生成在线查询集合
5. 规划风险维度（投诉、事实争议、官方回应、跨平台扩散等）

### Step B. Retriever

Retriever 走两条路：

- **本地向量路**：先查 `data/local_vector_index.jsonl`
- **在线路**：
  - 调用搜索 provider 拿 snippet
  - 选高价值 URL
  - 调用 `selenium-opinion-crawler` skill 抓 detail

### Step C. Summarizer

把证据整理成：

- 概览
- 主题簇
- 数据缺口

### Step D. Analyzer

先调用 `opinion-analysis-toolkit` skill，算出：

- 情绪分布
- 平台分布
- 来源分布
- 关键词频次
- 规则主题簇
- 时间线/爆点
- 风险分

然后再让 LLM 解释：

- 当前主叙事是什么
- 风险等级是多少
- 下一步要补抓什么数据
- 公关或运营动作建议是什么

## 3. 配置 DeepSeek

不要把 key 写死进代码。用环境变量：

```bash
cp .env.example .env
export DEEPSEEK_API_KEY="你的key"
export SEARCH_BACKEND="ddgs"
```

DeepSeek 走 OpenAI 兼容接口，所以代码里直接用 `openai` SDK 风格封装。

## 4. 先跑一个本地 mock

```bash
python -m app.cli "星海咖啡 添加剂 风波" --mock
```

执行后会在 `outputs/` 下生成：

- `run.json`
- `report.md`

## 5. 启动 API

```bash
uvicorn app.main:app --reload
```

请求示例：

```bash
curl -X POST http://127.0.0.1:8000/analyze \
  -H 'Content-Type: application/json' \
  -d '{"query":"星海咖啡 添加剂 风波","mock":true}'
```

## 6. 技术替换建议

### 你现在就能直接替换的部分

- 默认直接用 `DDGSSearchProvider`
- 进一步可换成 `SerpAPISearchProvider`
- 把 `LocalHashVectorStore` 换成 `Qdrant`
- 把规则主题簇换成 `BERTopic`
- 把基础情绪词典换成 `cntext` / `PaddleNLP`
- 把 burst 检测换成 `ruptures`

## 7. 为什么这样拆

因为你要的是“大项目”，不是一次性脚本。

这个拆法的优点是：

- **可替换**：搜索、抓取、向量库、分析模型都能换。
- **可审计**：分析 skill 先给 raw metrics，再让 LLM解释。
- **可扩展**：以后可以接 LangGraph、多 worker、任务队列。
- **可控**：高风险的抓取逻辑和分析逻辑被拆成 skill/tool，不会跟业务逻辑糊在一起。

## 8. 下一步升级路线

1. 确认 `search_backend` 使用 `ddgs` 或 `serpapi`
2. 把 `vector_store` 换成 `Qdrant`
3. 在分析 skill 里加入：
   - BERTopic
   - cntext
   - ruptures
4. 用 LangGraph 重构 `pipeline.py` 为真正图执行
5. 接入任务队列、缓存、告警、仪表盘

## 9. GitHub 工具调研

看这里：

- `docs/github-tool-survey.md`
- `docs/architecture.md`

这两个文件是你后面做技术选型和写立项/方案书时最有用的部分。
