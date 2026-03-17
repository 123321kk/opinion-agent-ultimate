# 参数说明

本文集中说明这个项目当前有哪些参数、参数在哪里改、怎么生效，以及每个参数的具体作用。

## 1. 参数入口在哪里

当前项目有两类参数入口：

### 1.1 命令行参数

定义位置：

- [cli.py](/Users/a007/Documents/ana/opinion-agent-ultimate/app/cli.py)

当前支持：

- `query`
- `--mock`
- `--demo`
- `--llm-denoise`

命令行参数只对本次运行生效。

### 1.2 环境变量参数

定义位置：

- [settings.py](/Users/a007/Documents/ana/opinion-agent-ultimate/app/settings.py)

示例文件：

- [.env.example](/Users/a007/Documents/ana/opinion-agent-ultimate/.env.example)

真实本地配置文件：

- [.env](/Users/a007/Documents/ana/opinion-agent-ultimate/.env)

环境变量会在 `load_settings()` 时读取，如果 `.env` 里写了值，运行时就会自动带上。

## 2. 如何更改参数

### 2.1 改一次性参数

直接改命令行。

例子：

```bash
python -m app.cli "华为加班员工猝死" --llm-denoise
```

### 2.2 改默认参数

直接修改项目根目录的 `.env`。

例如你想把 crawler 超时从 30 秒改成 20 秒：

```bash
CRAWLER_TIMEOUT_SECONDS=20
```

例如你想默认打开 LLM 去噪：

```bash
ENABLE_LLM_DENOISE=true
```

改完以后，重新执行命令就会生效。

## 3. 命令行参数说明

### `query`

作用：

- 要分析的目标事件、争议、话题或品牌问题

示例：

```bash
python -m app.cli "华为加班员工猝死"
```

影响：

- 决定计划器生成什么搜索词
- 决定检索器怎样判断相关性
- 决定最终报告主题

建议：

- 尽量写成“主体 + 事件”的形式
- 比如 `品牌 + 风波`、`公司 + 裁员`、`产品 + 投诉`

不建议：

- 只写太短的泛词，比如 `华为`
- 因为会让搜索空间太大，噪声会明显上升

### `--mock`

作用：

- 强制使用本地 `MockLLM`

影响：

- 不调用 DeepSeek
- 适合离线调试、单元测试、演示
- 输出稳定，但智能性明显弱于真实模型

适用场景：

- 你只想验证代码链路是不是通
- 你不想消耗模型调用
- 你当前没有可用 API key

### `--demo`

作用：

- 启用 demo/mock 样例数据

影响：

- 会加载 `data/seed_records.jsonl`
- 适合演示，不适合真实分析

适用场景：

- 想快速看一遍报告长什么样
- 搜索源不可用时做前端/报告模板调试

注意：

- 真实模式下不建议开
- 否则有可能把样例证据混进结果里

### `--llm-denoise`

作用：

- 启用第二层 LLM 证据去噪

影响：

- 规则过滤之后，再让模型判断一部分候选证据是否真正相关
- 通常能进一步压噪声
- 但会明显增加运行时间

适用场景：

- query 比较复杂
- 搜索结果混入大量二手稿、泛话题、弱相关页面
- 你更关心结果质量而不是速度

注意：

- 不是无限判别全部候选，当前代码里有限额
- 即便如此，也会比不加这个参数慢

## 4. 环境变量参数说明

### `DEEPSEEK_API_KEY`

定义位置：

- [settings.py](/Users/a007/Documents/ana/opinion-agent-ultimate/app/settings.py)

作用：

- DeepSeek 的 API Key

影响：

- 有值：用真实 LLM
- 没值：自动退回 `MockLLM`

建议：

- 真实运行必须填
- 不要把真实 key 提交到 git 或发到聊天里

### `DEEPSEEK_BASE_URL`

作用：

- DeepSeek 的兼容接口地址

默认值：

- `https://api.deepseek.com`

什么时候改：

- 你接了兼容代理
- 你有企业网关或中转层

一般情况下：

- 保持默认即可

### `DEEPSEEK_MODEL`

作用：

- 指定 DeepSeek 使用的模型名

默认值：

- `deepseek-chat`

什么时候改：

- 你要切换到别的兼容模型
- 你的网关对外暴露的模型名不同

### `SEARCH_BACKEND`

作用：

- 选择在线搜索后端

当前支持：

- `ddgs`
- `serpapi`

其他值或空值：

- 相当于禁用在线搜索

影响：

- 决定系统能不能查真实外部结果

建议：

- 默认先用 `ddgs`
- 如果你后面要更稳的搜索结果，可以考虑 `serpapi`

### `SERPAPI_API_KEY`

作用：

- SerpAPI 的鉴权 key

什么时候需要：

- 只有 `SEARCH_BACKEND=serpapi` 时才需要

### `DDGS_REGION`

作用：

- 控制 DDGS 的地域/语言偏好

默认值：

- `cn-zh`

影响：

- 更偏中文结果还是更偏国际结果

建议：

- 中文舆情默认保留 `cn-zh`

### `DDGS_TIMEOUT_SECONDS`

作用：

- 单次 DDGS 搜索超时秒数

默认值：

- `10`

什么时候改：

- 你经常看到 `search_failed:*timeout*`
- 网络比较慢

建议：

- 可尝试调到 `15` 或 `20`

### `VECTOR_BACKEND`

作用：

- 本地向量检索后端名字

当前状态：

- 当前真实链路里，本地向量检索没有启用

所以现在：

- 这个参数保留兼容意义大于实际作用

### `LOCAL_VECTOR_DIM`

作用：

- 本地哈希向量维度

当前状态：

- 真实模式基本不使用

### `CRAWL_LIMIT`

作用：

- 最多抓多少个详情页 URL

默认值：

- `5`

影响：

- 值越大，抓到正文的机会越大
- 但运行会更慢
- 也更容易遇到慢站点和抓取失败

建议：

- 日常用 `3~5`
- 想多抓可以调到 `8`，但不建议一上来很大

### `CRAWLER_TIMEOUT_SECONDS`

作用：

- crawler 子进程硬超时

默认值：

- `30`

影响：

- 某个站点再慢，超过这个时间就直接放弃
- 防止整条命令挂死

建议：

- 如果你更重视速度，可以调到 `20`
- 如果你想容忍更慢的网站，可以调到 `40` 或 `60`

### `PLANNER_PROBE_LIMIT`

作用：

- 计划器在正式扩词前，先做背景摸底时取多少条结果

默认值：

- `2`

影响：

- 值太小：背景摘要可能不够
- 值太大：意义不大，还会拖慢规划阶段

建议：

- 一般 `2~3` 就够

### `ENABLE_LLM_DENOISE`

作用：

- 是否默认启用 LLM 去噪

支持值：

- `true`
- `false`
- `1`
- `0`
- `yes`
- `no`

影响：

- 开启后，不传 `--llm-denoise` 也会默认启用 LLM 去噪

建议：

- 如果你平时更关心结果质量，可以设为 `true`
- 如果你更关心速度，建议保持 `false`，按需用命令行开

## 5. 参数优先级

当前优先级可以简单理解为：

1. 命令行显式参数
2. `.env`
3. `settings.py` 里的默认值

例如：

- `.env` 里写了 `ENABLE_LLM_DENOISE=false`
- 但你命令行传了 `--llm-denoise`

最终还是会启用 LLM 去噪。

## 6. 最常用的几种改法

### 只想跑快一点

建议：

- 不加 `--llm-denoise`
- 把 `CRAWL_LIMIT` 调小
- 把 `CRAWLER_TIMEOUT_SECONDS` 调低一点

### 只想结果更干净

建议：

- 开 `--llm-denoise`
- 保持 `CRAWL_LIMIT=5`
- 不要把 timeout 设太低

### 只想验证链路

建议：

- 用 `--mock`

### 只想演示效果

建议：

- 用 `--mock --demo`

## 7. 推荐起步配置

如果你主要是做中文舆情试跑，我建议先用这组：

```bash
SEARCH_BACKEND=ddgs
DDGS_REGION=cn-zh
DDGS_TIMEOUT_SECONDS=10
CRAWL_LIMIT=5
CRAWLER_TIMEOUT_SECONDS=30
PLANNER_PROBE_LIMIT=2
ENABLE_LLM_DENOISE=false
```

然后按场景切换：

- 精细一点：运行时加 `--llm-denoise`
- 快一点：把 `CRAWL_LIMIT` 改成 `3`
- 更稳一点：把 `CRAWLER_TIMEOUT_SECONDS` 改成 `20~30`

## 8. 相关文件

如果你想自己继续改参数逻辑，核心文件在这里：

- [cli.py](/Users/a007/Documents/ana/opinion-agent-ultimate/app/cli.py)
- [settings.py](/Users/a007/Documents/ana/opinion-agent-ultimate/app/settings.py)
- [.env.example](/Users/a007/Documents/ana/opinion-agent-ultimate/.env.example)
- [parameters.md](/Users/a007/Documents/ana/opinion-agent-ultimate/docs/parameters.md)
