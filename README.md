# TradingAgents — 中国 A 股 Codex 版

面向中国 A 股的来源可追溯研究工具。项目只接受沪深 A 股代码，所有 LLM
任务都通过本机已登录的 Codex CLI 执行，不需要配置 OpenAI、Anthropic、
Gemini 等模型 API Key。

> 本项目用于研究，不构成投资建议，也不会连接券商或执行真实交易。

## 支持功能

- 六位 A 股代码和 `查询000997` 简化输入。
- 自动把沪市代码解析为 `.SS`，深市代码解析为 `.SZ`。
- 由独立 Codex CLI 子进程组成的多智能体分析。
- 市场、情绪、新闻、基本面、多空研究、交易和风险管理角色。
- Yahoo Finance 历史行情、指标、财务报表和新闻。
- 东方财富实时行情与资金流。
- 巨潮资讯官方公告。
- 腾讯实时行情、东方财富/新浪股票池和日 K 线回退。
- 确定性的 A 股低波动筛选。

不再提供通用市场 `analyze`、LangGraph 单 Agent 模式、多模型供应商选择、
checkpoint、Reddit、StockTwits 或 Alpha Vantage。

## 从 GitHub 安装

其他用户需要准备 Python 3.10+ 和 Codex CLI。项目复用用户本机的 Codex
登录，不需要另外填写 OpenAI API Key。

Windows PowerShell：

```powershell
git clone https://github.com/xiaohuizli/jiadeTrade.git
cd jiadeTrade
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
codex login
codex --version
.\.venv\Scripts\python.exe -m cli.main 000997
```

macOS/Linux：

```bash
git clone https://github.com/xiaohuizli/jiadeTrade.git
cd jiadeTrade
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
codex login
codex --version
python -m cli.main 000997
```

默认使用 `gpt-5.6-sol`。如果账户无法使用该模型，可复制 `.env.example` 为
`.env`，把 `TRADINGAGENTS_CODEX_MODEL` 改为账户可用的模型；如果系统找不到
`codex`，再设置 `TRADINGAGENTS_CODEX_CLI_PATH`。不要提交本机 `.env`、缓存、
报告或 Codex 登录信息。

## 在 Codex 中使用

用 Codex Desktop、CLI 或 IDE 扩展打开克隆后的仓库，并将仓库标记为可信。
Codex 会读取根目录的 `AGENTS.md` 和 `.agents/skills/a-share-query/SKILL.md`。
新建任务后可直接输入：

```text
查询000997
```

如果 Skill 没有自动触发，可以显式输入 `$a-share-query 查询000997`，或者使用
下面的命令行入口。Skill 更新后仍未出现时，请重新启动 Codex。

## 查询一只 A 股

最短写法：

```powershell
.\.venv\Scripts\python.exe -m cli.main 000997
.\.venv\Scripts\python.exe -m cli.main 查询000997
.\.venv\Scripts\python.exe -m cli.main 查询 000997
```

标准命令：

```powershell
.\.venv\Scripts\python.exe -m cli.main query 000997 --date 2026-07-14 --analysts market,news,fundamentals --depth 1 --output-language Chinese --agent-concurrency 2 --agent-timeout 600
```

保留的显式 `codex --ticker` 入口：

```powershell
.\.venv\Scripts\python.exe -m cli.main codex --ticker 600519 --date 2026-07-14 --analysts market,social,news,fundamentals
```

有效分析师键：

- `market`：行情、趋势和技术指标。
- `social`：基于已提供信息分析市场情绪，不虚构社交帖子。
- `news`：公司、行业和宏观催化剂。
- `fundamentals`：业务质量和财务报表。

所选分析师完成后，系统继续运行 Bull Researcher、Bear Researcher、
Research Manager、Trader、三类风险分析师及最终 Summary Agent。

## 代码解析

| 前缀 | 交易所 | 结果示例 |
|---|---|---|
| 600/601/603/605/688 | 上海 | `600519.SS` |
| 000/001/002/003/300/301 | 深圳 | `000997.SZ` |

其他市场代码、未知六位前缀和未来分析日期会在启动 Codex 前被拒绝。

## 低波动筛选

```powershell
.\.venv\Scripts\python.exe -m cli.main screen low-volatility --date 2026-07-14 --days 30 --max-daily-amplitude 3 --limit 50
```

公式：

```text
(当日最高价 - 当日最低价) / 前一有效交易日收盘价 × 100
```

窗口内每一天都不超过阈值才会匹配。筛选过程不调用 LLM。

## 数据与容错

Codex Agent 启动前会生成一份只读数据上下文，包括：

- 验证后的 OHLCV 和技术指标。
- 最近 10 条日 K。
- 实时行情。
- 基本面、资产负债表、现金流量表和利润表。
- 最近 30 天新闻。
- 最近 180 天巨潮公告。
- 东方财富资金流。

单个来源失败会在上下文中显示 unavailable，不会由模型补造数据。每个区块
最多约 2500 字符，避免上下文无限增长。

## Codex 配置

可选环境变量：

```dotenv
TRADINGAGENTS_CODEX_CLI_PATH=
TRADINGAGENTS_CODEX_MODEL=gpt-5.6-sol
TRADINGAGENTS_CODEX_SERVICE_TIER=fast
TRADINGAGENTS_CODEX_AGENT_TIMEOUT=600
TRADINGAGENTS_DATA_CACHE_DIR=
TRADINGAGENTS_NEWS_ARTICLE_LIMIT=20
```

Codex 可执行文件解析顺序：配置路径、`~/.codex/.sandbox-bin/codex.exe`、PATH。
子进程使用 `--sandbox read-only --ephemeral`。

## 测试

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_codex_cli.py tests/test_china_a_share_dataflows.py -q
.\.venv\Scripts\python.exe -m pytest -m unit -q
```

贡献代码前请阅读 `CONTRIBUTING.md`。当前功能状态和最近验证证据分别记录在
`feature_list.json` 与 `progress.md`。

## 目录

```text
cli/main.py                              A 股 CLI 与简化输入
tradingagents/codex/multi_agent.py       Codex 多智能体调度
tradingagents/codex/data_context.py      来源可追溯的数据上下文
tradingagents/llm_clients/codex_client.py Codex CLI 子进程封装
tradingagents/dataflows/china_a_share.py A 股专用数据源与回退
tradingagents/dataflows/y_finance.py     Yahoo 财务数据
tradingagents/dataflows/stockstats_utils.py OHLCV 缓存和指标
tradingagents/screening/                 确定性筛选器
```

## 来源与许可

本项目基于 [TauricResearch/TradingAgents](https://github.com/TauricResearch/TradingAgents)
进行修改，当前发行版聚焦中国 A 股、来源可追溯数据和本机 Codex CLI 多智能体分析。
项目继续遵循仓库内 `LICENSE` 所载的 Apache License 2.0；上游历史保留在
`CHANGELOG.md` 中。
