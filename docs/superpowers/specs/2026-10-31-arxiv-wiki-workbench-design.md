# Data Agent 研究工作台：arXiv 多源推送 + LLM Wiki 设计规格

- **日期**：2026-10-31
- **状态**：设计已获用户批准，待编写实现计划
- **来源**：brainstorming 会话产出，所有架构分叉均经用户逐项确认

## 1. 背景与目的

本目录 `data-agent-research/` 要建设为一个**长期的 data agent 研究工作台**：全自动的 arXiv 信息推送流水线 + LLM Wiki 风格的知识沉淀体系。目录内两个上游克隆仓库作为参考实现，不作为运行组件：

- `daily-arXiv-ai-enhanced/` — 参考：每日流水线形态、paper 条目 Markdown 模板、去重思路
- `llm_wiki/` — 参考：LLM Wiki 模式（raw → wiki → schema 三层、index/log 导航、frontmatter + `[[双链]]` 规范）

**两个参考仓库是临时的**：所需资产（流水线形态、条目模板、去重思路、wiki 目录学）已在设计阶段吸收进本规格，工作台建成后两个目录将直接删除。流水线与 wiki 对它们**零运行时依赖**。

研究主题范围（已确认）：**数据分析 agent**（text-to-SQL、data science agent、自动数据分析）+ **数据工程×LLM**（NL2SQL、语义层、LLM+数据库、data discovery/cleaning、数据基础设施）。

## 2. 目标 / 非目标

**目标**

1. 每日全自动：抓取 arXiv → 过滤 → DeepSeek 打分/摘要/高分全文深挖 → 生成当日 digest 落盘
2. 提醒式知识沉淀：Claude Code 作为 wiki 维护者，开会话时检查待沉淀项，确认后 ingest
3. 数据源可扩展：源适配器架构，后续公众号等新源接入时下游零改动
4. 分层深度挖掘（映射读论文方法论，见 §5.3）：中分篇三要素理解；高分篇"可重现"级深挖（方法管线/实验设置/代码链接/复现要点），而不止摘要速览
5. 高分论文全文双归档：PDF 落 `raw/arxiv/pdf/`（本地档案、离线可读、gitignore）+ ingest 时经本机 Zotero MCP 存入指定 collection 供人工精读

**非目标（明确排除）**

- 不实现公众号爬虫本身（只预留接口；微信无官方 API、反爬严格，接入时作为独立子项目）
- 不解析 LaTeX 源码兜底全文
- 不依赖 llm_wiki Tauri 桌面应用（纯 markdown + git；Obsidian 可随时打开本目录获得图谱视图）
- 不做 headless 全自动 ingest（token 不可控，由提醒式代替）

## 3. 已确认决策

| 决策点 | 结论 |
|---|---|
| 爬虫实现 | 自写轻量 Python 脚本，arXiv 官方 API，本地 launchd 定时 |
| 跟踪范围 | 数据分析 agent + 数据工程×LLM；分类 cs.DB / cs.AI / cs.CL / cs.LG / cs.SE |
| 自动化程度 | 全自动流水线（DeepSeek 参与打分+摘要+深挖），digest 离线可读 |
| wiki 维护者 | Claude Code（schema 写入顶层 CLAUDE.md），不兼容 Tauri 应用格式 |
| 沉淀触发 | 提醒式：digest/账本带待沉淀清单，开会话时 Claude 检查并提醒，用户确认后执行 |
| wiki 粒度 | 精简两类页面 `papers/` + `concepts/`；entities/comparisons 等需要时再加 |
| 全文深挖层 | DeepSeek 每日深挖（非 Claude ingest 时）；Claude 只做组织/双链/概念提炼 |
| 多源扩展 | 源适配器 + 统一 Item 模型；arXiv 是第一个实现 |
| 全文存档 | 高分 PDF 落 `raw/arxiv/pdf/`（gitignore 本地档案）+ ingest 时经本机 Zotero MCP 入指定 collection；**raw 只存原样内容（速览 digest + PDF），一切提炼归 wiki** |
| 分层策略 | 低分=摘要可查；中分=问题/方法/结论三要素；高分=可重现级深挖+PDF；映射 Keshav 三遍法 / Andrew Ng 多遍法的渐进投入 |

## 4. 顶层结构

```
data-agent-research/
├── CLAUDE.md                    # schema：wiki 规则 + ingest/query/lint 规程 + 会话提醒指令
├── .gitignore                   # 排除 .env、两个参考仓库、运行时产物
├── .env                         # DeepSeek 凭据（已存在；建议轮换，见 §11）
├── config/
│   ├── topics.yaml              # 分类、关键词及权重、打分阈值（全局）
│   └── sources.yaml             # 启用的数据源列表（当前仅 arxiv）
├── pipeline/                    # Python 包，uv 管理，依赖 httpx + pyyaml
│   ├── pyproject.toml
│   ├── cli.py                   # 入口：run / backfill
│   ├── sources/
│   │   ├── base.py              # SourceAdapter 接口 + 统一 Item 模型
│   │   └── arxiv.py
│   ├── filter.py                # 关键词加权过滤
│   ├── enrich.py                # 两段式 DeepSeek 增强
│   ├── digest.py                # 合并各源产出 → 每日 digest
│   ├── state.py                 # index.jsonl 账本
│   └── logs/                    # YYYY-MM.log 运行日志
├── raw/
│   ├── daily/YYYY-MM-DD.md      # 每日 digest：分层速览 + 深挖产出存档（人读入口）
│   └── arxiv/
│       ├── index.jsonl          # 迷你账本：id/date_seen/score/status/zotero_status/has_pdf
│       └── pdf/YYYY-MM/*.pdf    # 完整论文原样，一篇一文件（gitignore，本地档案）
├── wiki/
│   ├── index.md                 # 内容目录（papers + concepts 两张表）
│   ├── log.md                   # ## [YYYY-MM-DD] ingest | 标题（可 grep）
│   ├── papers/                  # 每篇高分论文一页
│   └── concepts/                # 主题/概念页，双链枢纽
├── daily-arXiv-ai-enhanced/     # 临时参考，建成后删除（.gitignore 排除）
└── llm_wiki/                    # 同上
```

## 5. 流水线设计

### 5.1 源适配器与统一 Item 模型

`sources/base.py` 定义：

```python
class SourceAdapter(Protocol):
    source_id: str                       # "arxiv"、"wechat"…
    def fetch(self, window_days: int) -> list[Item]: ...
```

统一 Item 字段（下游 filter/enrich/digest 只认它）：

```yaml
id: arxiv:2610.12345            # {source}:{native_id}，全局唯一，账本主键
source: arxiv
type: paper                     # paper | article | …（沉淀路由依据）
title / authors                 # 公众号文章的 authors = 公众号名
url / published_date
abstract                        # 摘要或文章导语
content                         # 全文（可空；公众号文章天然有全文）
```

### 5.2 fetch 与 filter

- **fetch**：arXiv API（`export.arxiv.org/api/query`）按分类查询，滑动窗口 3 天（默认，可配），礼貌限速 3 req/s。不在 API query 里拼关键词（脆弱），分类全集拉回后本地过滤。
- **filter**：对 title+abstract 做关键词加权匹配（topics.yaml 定义关键词与权重，可按源覆盖），权重和 ≥ `filter_min_weight` 者进入候选（预期 10–40 篇/天）。

### 5.3 enrich（分层增强，全部 DeepSeek）

分层策略映射读论文方法论——Keshav 三遍法（Pass 1 筛选 / Pass 2 理解 / Pass 3 "virtual re-implement"）与 Andrew Ng 多遍法的共同原则是**渐进投入：单位时间处理量优先，投入与价值成正比**。

- **第一段（全部候选，批处理）**：重要性打分（1–10）+ 一句话中文速览 + **三要素提取：问题 / 方法 / 结论**（基于摘要；中分篇的核心产出，对应 Pass 2 的理解深度）+ 摘要中可得的关键细节（数据集 / benchmark 名等）。约 20 篇/次批量调用，要求 JSON 输出。
- **第二段（仅 score ≥ 8，默认阈值可配）——"可重现"导向深挖（对应 Pass 3）**：抓 `arxiv.org/html/{id}` 全文 + **下载 PDF 落盘 `raw/arxiv/pdf/YYYY-MM/{id}.pdf`**，提取字段：问题定义 / 方法管线 / 关键技术 / 实验设置（数据集、指标、基线、关键超参）/ **代码与工件链接** / **隐含假设与复现要点** / 局限 / 与相关工作的差异。版本号记入账本保证证据可复现；深挖产出全文存档于 digest 折叠区。
- 模型与端点从 `.env` 读取（`DEEPSEEK_API_URL` / `DEEPSEEK_API_MODEL` / `DEEPSEEK_API_KEY`）。

### 5.4 digest

`raw/daily/YYYY-MM-DD.md` 单一日读入口，按源分节，段内按分数分层呈现（与 §5.3 分层一致）：

1. **高分深挖区（score ≥ 8）**：逐篇展开——标题/分数/速览/三要素 + `<details>` 折叠的深挖全文（方法管线、实验设置、复现要点、代码链接）+ 本地 PDF 路径
2. **中分速览区（6–7.9）**：表格列出，每篇附三要素与关键细节
3. **低分区（< 6）**：标题 + 速览 + `<details>` 折叠的摘要原文——**保留可查，不展开**
4. **尾部待沉淀清单**：高分条目 id 列表（供会话提醒与 ingest）

### 5.5 state 账本

`raw/arxiv/index.jsonl` 追加式，每行 `{id, date_seen, score, status, zotero_status, has_pdf}`（模式泛化：每个源自管 `raw/{source}/index.jsonl`）：

- status: `digested`（已入 digest，待沉淀）→ `ingested`（已建 wiki 页）
- zotero_status: `pending`（ingest 已完成但 Zotero 归档失败，挂账待补）→ `ok`（归档成功）；ingest 前无此字段
- has_pdf：高分/升格篇为 true（PDF 已落 `raw/arxiv/pdf/`）
- 去重主键；**幂等保证**：重跑同一天，已 digested 的条目跳过，不重复调 LLM
- Claude ingest 完成后将对应行 status 翻为 `ingested`（此操作写进 CLAUDE.md 规程）

### 5.6 CLI

```
uv run pipeline run                    # 日常：滑动窗口抓取+全流程
uv run pipeline backfill --days N      # 回填：初始建库或补漏（--since YYYY-MM-DD 亦可）
```

### 5.7 配置

`topics.yaml`（初始稿，实现时可再调）：

```yaml
categories: [cs.DB, cs.AI, cs.CL, cs.LG, cs.SE]
keywords:
  - {term: text-to-SQL, w: 5}
  - {term: NL2SQL, w: 5}
  - {term: data agent, w: 5}
  - {term: data science agent, w: 4}
  - {term: LLM agent, w: 3}
  - {term: agent benchmark, w: 3}
  - {term: semantic layer, w: 4}
  - {term: data cleaning, w: 3}
  - {term: data discovery, w: 3}
  - {term: table reasoning, w: 4}
  - {term: text-to-data, w: 3}
  - {term: 数据分析, w: 3}
filter_min_weight: 4        # 关键词权重和低于此值不进入候选
deep_dive_threshold: 8
window_days: 3
```

`sources.yaml`：

```yaml
sources:
  arxiv: {enabled: true}
```

## 6. Wiki 层设计（CLAUDE.md schema 内容大纲）

CLAUDE.md 是 wiki 的 schema 文档，包含以下章节（实现时写入）：

1. **目的**：data agent 研究工作台；读 wiki 先读 `wiki/index.md`
2. **目录地图**：§4 的结构说明与各目录职责
3. **页面模板**：
   - paper 页 frontmatter：`type / title / arxiv_id / source / score / date_ingested / url / sources[]（指向 digest 与本地 PDF 路径）/ concepts[[]]` + `zotero_item_key` / `citekey`（ingest 时经 Zotero MCP 回填，见规程第 4 条）；正文分节：TL;DR / 问题 / 方法管线 / 关键设计选择 / 实验 / **复现要点（代码链接、数据集、隐含假设）** / 与相关工作的差异 / 局限 / 链接。**页面是节选整理而非全文收录**（"数月后 5 分钟恢复理解"的知识卡，典型一两屏）：全文活在本地 PDF 与原文链接，深挖原始产出在 digest 存档；重点论文可在 ingest 时**读本地 PDF** 加厚方法节，深度按篇可调，形态始终是提炼
   - concept 页 frontmatter：`type / title / created`；正文：定义、当前认识、关键论文（`[[…]]`）、开放问题
4. **ingest 规程（提醒式）**：查账本 `status=digested` 高分条目 → 用户确认 → 基于 digest 中深挖产出写 paper 页（按需读本地 PDF `raw/arxiv/pdf/`，离线可用）→ 创建/更新 concept 页并织入双链 → **经本机 Zotero MCP 按 arXiv id 将论文（含 PDF）加入指定 collection（初始名 `Data Agent`，配置写在 CLAUDE.md），回填 frontmatter `zotero_item_key`/`citekey`；失败（如 Zotero 未启动）时跳过该篇并挂账 `zotero_status=pending`、log.md 标注，不阻塞 ingest，留待下次会话批量补做** → 更新 `index.md` → `log.md` 追加 `## [YYYY-MM-DD] ingest | 标题` → 账本 status 翻 `ingested`
5. **会话提醒（硬性指令）**：每次开会话检查两件事并主动报告："N 篇待沉淀"（账本 `status=digested`）；"M 篇待归档 Zotero"（账本 `zotero_status=pending`）。待归档项当初 ingest 时已获确认，**批量补归档无需逐篇再问**，报告后直接执行，成功翻 `ok`；再次失败则保持 pending 下次继续
6. **升格通道**：digest 中任一中分篇可当场升格——用户指定 → Claude 按 §5.3 第二段标准现场抓全文深挖 + 下载 PDF 入 `raw/arxiv/pdf/` → 建 paper 页 + Zotero 归档 → 账本更新 score 覆盖、`has_pdf=true`。中分不是死档
7. **lint 规程**：悬空双链检查、index.md 与实际文件一致性、frontmatter 完整性、log.md 前缀可 grep；ingest 时顺带或每月一次
8. **commit 约定**：`daily: YYYY-MM-DD digest` / `wiki: ingest {id}`

**前置依赖（Zotero 归档步骤）**：Zotero 桌面 + 一个本机 Zotero MCP server 已在 Claude Code 配置。实现计划须将其列为前置任务（当前会话未配置任何 Zotero MCP）。该依赖缺席时仅降级（跳过归档），不影响其余功能。

## 7. 错误处理与降级

原则：**digest 永远生成，单点失败不阻塞批次**。

| 故障点 | 行为 |
|---|---|
| arXiv API 限速/超时 | 3 req/s + 指数退避重试 3 次；彻底失败 → digest 标注"arXiv 源不可用"，3 天窗口次日自动补 |
| 论文无 HTML 全文 | 退化为摘要级深挖，digest 标注"无全文"；不解析 LaTeX |
| DeepSeek 第一段失败 | digest 退化为纯关键词过滤结果（原文摘要直出，标注"未增强"） |
| DeepSeek 第二段失败 | 该篇只出速览，不阻塞批次 |
| LLM 非法 JSON | 重试 1 次，仍失败按降级处理 |
| 任何异常 | 写 `pipeline/logs/YYYY-MM.log`，exit ≠ 0；不做 launchd 自动重试（窗口兜底） |

## 8. 测试策略

- pytest 单测：关键词加权过滤、账本去重/幂等、digest 渲染（golden file）、topics.yaml 校验（启动 fail-fast）
- HTTP 全 mock，测试不打真实 API；prompt 本身不测（非确定性），只测 JSON 解析容错
- 验收 = `uv run pipeline backfill --days 3` 真跑三天数据，产出 3 份 digest + 账本一致
- CLAUDE.md 规程不可单测 → 由 lint 规程弥补

## 9. 运维

- **launchd**：`~/Library/LaunchAgents/com.dataagent.research.plist`，每日 10:30（arXiv 公告约北京次日 09:00 可见后），stdout/stderr 落 `pipeline/logs/`
- **git**：顶层 `git init -b main`；conventional commits；两个参考仓库建成验收后删除，并同步移除 .gitignore 中对应条目
- **默认值**（均写入配置可改）：深挖阈值 8、窗口 3 天、digest 只展开高分篇

## 10. 扩展点

### 10.1 新数据源（以公众号为例，未来独立子项目）

1. 新建 `pipeline/sources/wechat.py` 实现 `SourceAdapter`，产出 `type: article` 的 Item（正文进 content，跳过第二段全文抓取）
2. `sources.yaml` 启用；`raw/wechat/` 目录由该源自管（含自己的 index.jsonl 账本）
3. digest 自动多出"今日公众号"一节（digest.py 合并逻辑源无关）
4. CLAUDE.md 增加沉淀路由：article → 新页面类型（如 `wiki/articles/`），schema 预留该扩展点但不预建

### 10.2 Zotero

- **方向 B（已纳入本期，见 §6 规程第 4 条）**：ingest 时经本机 Zotero MCP 归档论文（含 PDF）到指定 collection。写入时点定在 ingest 而非每日深挖，原因：MCP 是 Claude Code 的能力、脚本不可用；经确认才入库保持 Zotero 库卫生；arXiv 按 id+版本可重抓，零天存档无必要
- **方向 A（扩展点）：Zotero 作为数据源** —— Better BibTeX 把指定 collection 自动导出为 JSON 至固定路径，`sources/zotero.py` 读取并归一为 Item，走既有流水线（与公众号接入同构）

## 11. 安全注意

- `.env` 已含明文 DeepSeek key 且存在了一段时间：**建议用户尽快在 DeepSeek 平台轮换该 key**
- `.gitignore` 必须在首次 commit 前就位，确保 `.env` 永不入库
- `raw/arxiv/pdf/` 在 `.gitignore` 中：PDF 二进制不入 git（git 只管文本），本地 + Zotero 双份即备份
- 流水线日志不得打印完整 key

## 12. 验收标准

1. `backfill --days 3` 成功：3 份 digest 且**分层正确**（高分篇有 PDF 落盘+可复现级深挖，中分篇三要素，低分篇摘要折叠可查）、账本幂等（重跑不重复调 LLM）
2. launchd 次日 10:30 自动产出新 digest
3. 开新会话时 Claude 依据 CLAUDE.md 主动报出待沉淀数量
4. ingest 一篇高分论文：paper 页 + concept 双链 + index/log 更新 + 账本翻状态，全链路完成
5. lint 无悬空链接、index 与文件一致
6. ingest 一篇论文后，Zotero 指定 collection 出现该条目（含 PDF）且 paper 页记有 `zotero_item_key`；Zotero MCP 缺席时 ingest 仍完成、账本挂 `zotero_status=pending`，**下次会话被提醒并批量补归档成功**
