# 舆情命令运行技术说明

本文说明下面这条命令在项目里会触发什么，以及当前版本的技术细节、降级逻辑和已知行为：

```bash
python -m app.cli "华为加班员工猝死" --llm-denoise
```

如果不带 `--llm-denoise`，流程基本相同，只是不会启用第二层 LLM 去噪。

## 1. 入口

入口在 `app/cli.py`。

CLI 负责三件事：

1. 解析命令行参数
2. 调用 `build_pipeline(...)` 装配流水线
3. 调用 `pipeline.run(query)`，最后把 `run.json` 对应的数据结构打印到标准输出

当前支持的核心开关：

- `--mock`：强制使用本地 `MockLLM`
- `--demo`：启用 `seed_records.jsonl` 演示数据
- `--llm-denoise`：启用第二层 LLM 证据去噪

## 2. 配置加载

`build_pipeline()` 会先执行 `load_settings()`，读取项目根目录 `.env`。

当前和运行链路最相关的配置项有：

- `DEEPSEEK_API_KEY`
- `SEARCH_BACKEND`
- `CRAWL_LIMIT`
- `CRAWLER_TIMEOUT_SECONDS`
- `PLANNER_PROBE_LIMIT`
- `ENABLE_LLM_DENOISE`

当前实现里，本地向量检索已经关闭，`vector_store = None`，所以不会再从旧本地索引里召回演示样例。

## 3. 组件装配

整条流水线由下面几个核心组件组成：

- `KeywordPlanner`
- `HybridRetriever`
- `EvidenceSummarizer`
- `OpinionAnalyzer`
- `ReportWriter`

### 3.1 LLM 选择

LLM 选择逻辑如下：

- 显式 `--mock` 时，使用 `MockLLM`
- 没有 `DEEPSEEK_API_KEY` 时，也退回 `MockLLM`
- 否则使用 `DeepSeekLLM`

当前版本已经把提示词改成了：

- 字段名保持英文 schema
- 字段值统一要求输出简体中文

所以总结器和分析器的新结果应该是中文，不再混英文段落。

### 3.2 搜索提供器

搜索提供器的挂载规则：

- `--demo` 或 `--mock` 时，允许启用 `ManualSearchProvider`
- `SEARCH_BACKEND=ddgs` 时，启用 `DDGSSearchProvider`
- `SEARCH_BACKEND=serpapi` 时，启用 `SerpAPISearchProvider`

真实模式下不再默认启用 `manual seed`。

### 3.3 Skills

系统会尝试加载两个本地 skill：

- `skills/selenium-opinion-crawler`
- `skills/opinion-analysis-toolkit`

如果目录存在就挂载，否则对应能力禁用。

## 4. 主流程总览

`pipeline.run(query)` 的顺序如下：

1. `planner.plan(query)`
2. `retriever.retrieve(plan)`
3. `summarizer.summarize(records)`
4. `analyzer.analyze(records, summary, output_dir)`
5. `reporter.write(run, output_dir)`

## 5. 计划器阶段

计划器位于 `app/planner.py`。

它的职责是把原始自然语言问题改写成一组适合搜索和核验的结构化计划。

### 5.1 关键词抽取

当前版本不再盲目做双字切分拼接，而是先抽取更有意义的事件词，例如：

- 主体词：如 `华为`
- 事件词：如 `猝死`
- 补充事实词：如 `员工`、`加班`

因此像 `华为加班员工猝死` 这种 query，计划器现在更倾向于得到：

- `华为`
- `猝死`
- `员工`
- `加班`
- `华为加班员工猝死`

不会再生成 `为加`、`工猝` 这种脏词。

### 5.2 背景摸底

如果搜索提供器可用，计划器会先拿原始 query 做一次 probe 搜索，取少量结果生成 `background_summary`。

这一步的目标不是拿最终证据，而是给后续 LLM 一个初步外部背景。

### 5.3 事实型搜索模板

当前版本已经把 query 扩展改成“事件事实模板优先”。

例如原始 query 是：

```text
华为加班员工猝死
```

计划器会优先构造这类搜索词：

- `华为 员工 猝死`
- `华为 加班 猝死`
- `华为 猝死 官方回应`
- `华为 猝死 时间线`
- `华为加班员工猝死`

不再默认生成：

- `华为 小红书`
- `华为 抖音`
- `华为 B站`

这种“主体词 + 平台名”的偏航 query。

## 6. 检索阶段

检索器位于 `app/retriever.py`，是当前整个系统最关键的控制层。

它负责：

- 执行在线搜索
- 做规则去噪
- 可选执行 LLM 去噪
- 调用 crawler 抓正文
- 对正文做质量验收
- 记录诊断信息

### 6.1 本地向量检索

当前关闭。

如果 `vector_store` 为空，会记录：

- `local_vector_search_disabled`

### 6.2 在线搜索

如果启用了 `ddgs` 或 `serpapi`，检索器会遍历 `plan.search_queries` 逐条搜索。

搜索失败不会中断全流程，而是记诊断：

- `search_failed:<query>:<error>`

### 6.3 第一层规则去噪

搜索结果进来后，不会直接喂给总结器，而是先做规则过滤。

当前过滤逻辑包括：

- 域名噪声黑名单
- 色情/教程/内容农场关键词过滤
- 基于原始 query 的主体词和事件词相关性过滤
- `manual-seed` 在 demo/mock 模式下保留

被规则丢弃的结果会记成：

- `search_filtered:<url-or-title>`

### 6.4 第二层 LLM 去噪

如果显式传了 `--llm-denoise`，或 `.env` 中启用了 `ENABLE_LLM_DENOISE=true`，系统会在规则过滤后再做一层 LLM 判别。

这一层让模型回答一个更窄的问题：

- 这条证据是否与目标事件本身或其事实核验直接相关？

它会尽量拒绝：

- 泛健康提醒
- 同名歧义
- SEO 内容农场
- 色情站
- 教程站
- 弱相关侧话题

被 LLM 去噪丢弃的结果会记成：

- `llm_denoise_filtered:<url-or-title>`

为了避免逐条调用模型过慢，当前只对前一批候选做 LLM 去噪，不是无限扩张。

## 7. 详情页抓取阶段

抓取逻辑通过 `CrawlerSkillTool` 调用：

- `skills/selenium-opinion-crawler/scripts/crawl_url.py`

只有满足下面条件的结果才会进入 crawler：

- 有 URL
- 来源是真实搜索结果
- 在 `CRAWL_LIMIT` 限制范围内

### 7.1 抓取策略

当前抓取策略是：

1. 优先 Selenium + Chrome
2. Chrome 不可用时尝试 Safari WebDriver
3. 浏览器链路不可用时退回 `requests`

### 7.2 硬超时

当前版本已经给 crawler 子进程加了硬超时。

默认值：

- `CRAWLER_TIMEOUT_SECONDS=30`

也就是说，某个 URL 再慢，也只会卡住最多 30 秒，然后直接被跳过，不会把整条命令无限挂死。

超时会被记成类似：

- `crawl_failed:<url>:[crawl_url] error: timed_out_after_30s url=<url>`

### 7.3 正文质量验收

crawler 返回的内容不会无脑保留，还会做一轮正文质量判断。

当前会丢弃这类页面：

- 导航栏为主
- 栏目聚合页
- 登录页
- “首页 / 注册 / 分类浏览 / 联系我们”之类 boilerplate 占比过高
- 和原始 query 事实词重合度太低

被丢弃会记成：

- `crawl_discarded_low_quality:<url>`

### 7.4 浏览器告警与失败

如果抓取成功但存在降级或浏览器问题，会写：

- `crawl_warning:<url>:<warning>`

彻底失败则写：

- `crawl_failed:<url>:<error>`

成功保留的抓取数会写：

- `crawl_success_count:<n>`

## 8. 终端进度输出

当前版本已经加了运行时进度提示，输出到标准错误。

你在终端里会看到类似：

```text
[crawler] 1/3 开始抓取: 某篇文章标题 | https://example.com/a
[crawler] 1/3 抓取成功并保留: https://example.com/a
[crawler] 2/3 正文质量不足，已丢弃: https://example.com/b
[crawler] 3/3 抓取失败: https://example.com/c | [crawl_url] error: timed_out_after_30s ...
```

它的作用不是改变结果，而是让命令在运行时“有呼吸”，避免用户误以为完全卡死。

## 9. 总结器阶段

总结器位于 `app/summarizer.py`。

输入是通过去噪和抓取验收后的最终证据集合。

输出结构为：

- `overview`
- `themes`
- `data_gaps`
- `evidence_count`

如果 DeepSeek 可用，会生成更自然的中文主题总结。

如果失败，则退回本地启发式汇总。

## 10. 分析器阶段

分析器位于 `app/analyzer.py`，由两层组成。

### 10.1 指标分析层

先调用 `OpinionAnalysisSkillTool` 执行：

- `skills/opinion-analysis-toolkit/scripts/analyze_records.py`

会在输出目录里生成：

- `analysis_input.jsonl`
- `analysis_metrics.json`

主要负责：

- 情绪分布
- 来源分布
- 平台分布
- 热词频次
- 主题簇
- 爆点/突变

### 10.2 LLM 解释层

然后把：

- `summary`
- `metrics`

送给 LLM，请它输出：

- `risk_level`
- `risk_score`
- `narratives`
- `recommendations`
- `diagnostics`

当前版本已经做了两层防御：

- 提示词要求内容值统一输出中文
- 即使模型返回 `dict` 列表，后续也会归一化成字符串列表，避免渲染 `report.md` 时崩溃

## 11. Notice 与诊断

流水线会根据证据和诊断自动生成 notice。

典型 notice 包括：

- 未检索到真实外部证据
- 当前结果全部来自 manual seed
- 在线搜索未启用
- 报告可能主要基于搜索摘要
- 部分详情页抓取已降级

诊断信息会保留更多底层细节，例如：

- 哪条搜索 query 失败
- 哪个 URL 被规则去噪过滤
- 哪个 URL 被 LLM 去噪过滤
- 哪个 URL 抓取超时
- 哪个 URL 被正文质量验收丢弃

这些都会进入：

- `run.json`
- `report.md`

## 12. 输出目录

每次运行会生成一个输出目录：

```text
outputs/<query_slug>_<UTC时间戳>/
```

例如：

```text
outputs/华为加班员工猝死_20260317T120447Z/
```

常见文件包括：

- `run.json`
- `report.md`
- `analysis_input.jsonl`
- `analysis_metrics.json`

其中：

- `run.json` 适合程序读取
- `report.md` 适合人工阅读

## 13. 为什么有时看起来“卡住”

当前版本已经尽量做了两层缓解，但仍要区分两种情况：

### 13.1 真卡住

过去的真卡住主要来自 crawler 子进程。

现在已经通过硬超时限制住，单个 URL 最多卡 `CRAWLER_TIMEOUT_SECONDS` 秒。

### 13.2 看起来没输出，但其实在工作

这通常发生在：

- 在线搜索还没结束
- LLM 去噪正在对候选证据逐条判别
- 总结器或分析器正在等模型返回

当前至少 crawler 段已经有实时进度输出；如果需要，后续还可以继续给“搜索阶段”和“LLM 去噪阶段”补同类进度提示。

## 14. 当前已知限制

尽管当前版本已经比最初稳很多，但仍有这些限制：

- 搜索结果仍然受外部搜索源质量影响
- 事实相近但不是同一事件的报道仍可能混入
- 二手聚合稿、泛健康稿还不能百分百剔干净
- 某些动态页、登录页、反爬页仍可能抓不到正文
- `--llm-denoise` 会提高结果质量，但也会显著增加耗时

## 15. 一句话总结

当前这条命令本质上执行的是一条：

```text
事实型规划 -> 在线搜索 -> 规则去噪 -> 可选 LLM 去噪 -> 正文抓取 -> 正文质检 -> 总结 -> 分析 -> 写报告
```

相较最初版本，它已经具备：

- 不再默认混入演示样例
- 不再用平台拼接词把 query 带歪
- 规则和 LLM 双层去噪
- crawler 子进程硬超时
- 终端进度输出
- 报告内容强约束为中文

因此它已经从“能跑的 demo”进一步收敛成了“可控、可诊断、能降级”的轻量舆情分析流水线。
