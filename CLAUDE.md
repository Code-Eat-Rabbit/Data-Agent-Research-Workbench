# Data Agent 研究工作台 —— Wiki Schema 与维护规程

本文件是这个 wiki 的 schema。任何 Claude Code 会话在本目录工作时，先读本文件并遵守规程；你是本 wiki 的维护者。研究主题：数据分析 agent（text-to-SQL、data science agent、自动数据分析）+ 数据工程×LLM（NL2SQL、语义层、LLM+数据库、data discovery/cleaning）。

## 1. 目的与总则

- 回答研究问题、检索资料：**先读 `wiki/index.md`，不要全局扫目录**。
- 流水线（每日 launchd 10:30 自动运行）产出原始层；wiki 是唯一的知识提炼层。

## 2. 目录地图

- `raw/daily/YYYY-MM-DD.md` — 每日 digest（分层速览 + 深挖产出存档），人读入口
- `raw/inbox.txt` — 种子收件箱（gitignore）：一行一条 arxiv 链接/id，`pipeline run` 自动消费
- `raw/seeds/YYYY-MM-DD.md` — 种子批次存档（与每日 digest 高分区同构，追加式）
- `raw/arxiv/index.jsonl` — 论文账本（状态机：`digested` → `ingested`）
- `raw/arxiv/pdf/YYYY-MM/*.pdf` — 高分论文 PDF 本地档案（gitignore，离线可读）
- `wiki/papers/` — 每篇已沉淀高分论文一页（知识卡）
- `wiki/concepts/` — 概念/主题页，`[[双链]]` 枢纽
- `wiki/index.md` / `wiki/log.md` — 内容目录 / 操作日志
- `pipeline/`、`config/topics.yaml` — 每日流水线与订阅配置（改订阅不改代码）
- 手动跑流水线：`uv run --project pipeline --env-file .env pipeline run`（或 `backfill --days N`）

## 3. 页面模板

### paper 页 `wiki/papers/{arxiv-id}.md`

```markdown
---
type: paper
title: 论文标题
arxiv_id: "2610.12345"
source: arxiv
score: 9
date_ingested: 2026-11-01
url: https://arxiv.org/abs/2610.12345
sources: [raw/daily/2026-11-01.md, raw/arxiv/pdf/2026-11/2610.12345.pdf]
concepts: ["[[text-to-sql]]", "[[agent-benchmark]]"]
---

## TL;DR
## 问题
## 方法管线
## 关键设计选择
## 实验
## 复现要点
（代码链接、数据集、隐含假设）
## 与相关工作的差异
## 局限
## 链接
```

页面是**节选整理而非全文收录**（"数月后 5 分钟恢复理解"的知识卡，典型一两屏）。深挖原始产出在 digest 存档；需要更深细节时读本地 PDF 加厚方法节，深度按篇可调。

### concept 页 `wiki/concepts/{slug}.md`

```markdown
---
type: concept
title: text-to-SQL
created: 2026-11-01
---

## 定义
（一句话）

## 当前认识
（随沉淀持续更新）

## 关键论文
- [[2610.12345]] — 一句话为什么重要

## 开放问题
```

## 4. ingest 规程（提醒式）

1. 读 `raw/arxiv/index.jsonl`，取 `status=digested` 且 `score>=8` 的条目
2. 向用户报告待沉淀列表，**等用户确认**再动手
3. 每篇：读当日 digest 中的深挖产出（按需读本地 PDF）→ 写 paper 页
4. 创建/更新 concept 页并织入 `[[双链]]`：paper 页 `concepts` 字段与 concept 页"关键论文"列表**双向一致**
5. `wiki/index.md` 两张表各加一行
6. `wiki/log.md` 追加一行：`## [YYYY-MM-DD] ingest | 论文标题`
7. 账本对应行 `status` 改为 `ingested`（直接编辑该 jsonl 行）
8. commit：`wiki: ingest arxiv:{id}`

## 5. 查询规程（检索闭环）

回答研究问题固定路径：`wiki/index.md` 定位 → 相关 concept 页（跨论文认识）+ paper 页（单篇细节）→ 仍不够时回溯 `raw/daily/` digest 或本地 PDF 原文。**禁止用全局目录扫描代替 index 检索**。

## 6. 会话提醒（硬性指令）

每次会话开始：检查账本 `status=digested` 且 `score>=8` 的条数（与 §4 步骤 1 口径一致）；若 > 0，首条回复主动报告："有 N 篇高分论文待沉淀（最近 digest：raw/daily/{最新日期}.md）"。中低分条目仅入册不提醒（升格通道按需处理）。此检查由 `.claude/hooks/session_reminder.py`（SessionStart hook）确定性注入提醒文本，模型看到注入后按 §4 报告并等确认。

## 7. 升格通道

digest 中任一中分篇（score 6–7.9）可当场升格：用户指定 → 抓 `arxiv.org/html/{id}` 全文按深挖标准分析 + 下载 PDF 入 `raw/arxiv/pdf/YYYY-MM/` → 按 §4 步骤 3–8 建页沉淀 → 账本该行 `score` 更新、`has_pdf=true`。

## 8. 种子收件箱（事件驱动补种）

向 `raw/inbox.txt`（gitignore）追加 arxiv 链接或裸 id（一行一条，`#` 注释）即可补种重要文献。`pipeline run` / `backfill` 开头自动消费：按 id 抓元数据 → 完整深挖（全文三级降级：arxiv HTML → 本地 PDF + docling CLI → 仅摘要）→ 追加写入 `raw/seeds/YYYY-MM-DD.md` → 账本登记（`score=9`、`origin=seed`）。处理成功的行移出收件箱，失败的保留待下次重试；无法解析的行原样保留并警告。要立即处理可手动跑 `uv run --project pipeline --env-file .env pipeline run`（当日 daily digest 已存在时日程部分自动空转，只消费收件箱）。种子随后由 §6 提醒与 §4 ingest 正常沉淀，无任何特判。清单梳理约束：优先 2022-01 之后的文献。

## 9. lint 规程

ingest 后顺带执行，或每月一次：

1. 悬空双链：所有 `[[x]]` 都有对应 wiki 页；缺则补建或修正
2. index 一致性：index.md 表格与 papers/、concepts/ 实际文件一一对应
3. frontmatter 完整性：模板必填字段齐全
4. log.md 可 grep：`grep "^## \[" wiki/log.md` 逐行可解析
5. 账本一致：`status=ingested` 的条目都有对应 paper 页

## 10. commit 约定

- 流水线产物：`daily: YYYY-MM-DD digest` / `daily: backfill N days`
- wiki 沉淀：`wiki: ingest arxiv:{id}`
- 其他：conventional commits
