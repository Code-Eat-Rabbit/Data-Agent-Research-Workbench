# 种子文献收件箱（冷启动 + 事件驱动补种）设计

- 日期：2026-11-01
- 状态：已批准（brainstorming 会话定稿）
- 前置设计：`docs/superpowers/specs/2026-10-31-arxiv-wiki-workbench-design.md`

## 1. 背景与目标

项目已实现 arxiv 每日追踪流水线（fetch → filter → stage1 评分 → 高分深挖 → digest → 账本），但 wiki 知识层完全空白。研究领域（text-to-SQL、data science agent、数据工程×LLM）存在一批 2022 年以来的核心文献，需要作为**冷启动种子**纳入，使：

1. 首次沉淀后 wiki 有骨架可链（paper 页 + concept 页双链成网）
2. 之后任何时候（用户或 Claude 会话）发现重要经典遗漏，能**事件驱动**地随时补种

用户明确的心智模型：不是专门的批量导入命令，而是"往收件箱丢 URL，流水线自动消费"。

## 2. 需求与约束（用户已确认）

| 项 | 决定 |
|---|---|
| 种子来源 | Claude 帮用户梳理清单（领域知识 + Semantic Scholar 引用数据佐证），用户确认后写入收件箱 |
| 处理深度 | 完整深挖：全文 + deep_dive + PDF + digest 存档，与每日高分篇同构 |
| 来源范围 | 仅 arxiv |
| 规模 | 冷启动 10–20 篇 |
| 时间下限 | 清单梳理只选 **2022-01 及以后**的论文（软约束，流水线不硬拒更早的 id） |
| PDF 抽文本 | 复用**本机已装的 docling CLI**（v2.107.0），subprocess 调用，不加 Python 依赖 |
| 触发方式 | ① 每日 10:30 launchd 自动消费 ② 手动 `pipeline run`（或会话让 Claude 跑）立即处理；不做 launchd WatchPaths |
| 全文来源降级 | arxiv HTML → 本地 PDF + docling → 仅摘要（digest 显式标注） |

## 3. 总体架构

```
接口层   raw/inbox.txt（收件箱，gitignore，UTF-8）
         用户或 Claude 随时追加，一行一条 arxiv 链接/id
              │
事件循环  pipeline run / backfill 开头调用 process_inbox()
         （与 run_day 独立，日期用真实当天）
              │
              ▼
         fetch_by_id（arxiv API id_list 批量查询）
         → 账本去重（已入库的跳过）
         → stage1 批量（取速览/三要素，分数弃用，钦定 score=9）
         → 逐篇：全文获取（HTML→PDF/docling→摘要降级）+ deep_dive + PDF 下载
         → 追加写入 raw/seeds/YYYY-MM-DD.md（原子写，永不重写已有内容）
         → 账本登记 status=digested, score=9, origin=seed
         → 成功条目从收件箱移除；失败条目保留，下次运行重试
              │
沉淀层   零改动：score>=8 进入 CLAUDE.md §6 待沉淀提醒 → §4 ingest 建 wiki 页
```

两条流互不干扰：有机论文照旧落 `raw/daily/YYYY-MM-DD.md`（保持"已存在永不重写"约束），种子落 `raw/seeds/YYYY-MM-DD.md`（追加式），互不需要特判。

手动 `pipeline run` 的幂等性：当日 daily digest 已存在时 run_day 空转跳过，inbox 部分照常处理——等价于"立即处理收件箱"。

## 4. 详细设计

### 4.1 收件箱 `raw/inbox.txt`

- 位置：`raw/inbox.txt`，gitignore；文件不存在视为空收件箱（no-op，不自动创建）
- 解析规则（逐行）：
  - `strip` 后为空或以 `#` 开头 → 忽略
  - 正则提取 arxiv id：接受 `https://arxiv.org/abs/ID`、`.../pdf/ID`、`.../html/ID`、裸 `ID`，带不带 `vN` 版本号均可（版本忽略，取最新版）
  - 提取成功 → 待处理集合（文件内重复 id 去重）
  - 无法解析 → 该行保留原处，运行时 stderr 警告 + digest 注意区列出，**绝不静默丢弃**
- 生命周期：处理成功（含"已在账本，跳过"）的条目从文件移除；失败的保留。写回 = 只保留未处理行与注释行，原子写。全部处理后文件可为空文件。

### 4.2 触发点（`pipeline/cli.py`）

- `run` 与 `backfill` 两个子命令在执行日程逻辑**之前**调用 `process_inbox(repo_root, ...)`
- `process_inbox` 内部日期（seeds 文件名、date_seen、PDF 月份目录）一律用真实当天 `date.today()`，不随 backfill 的 `--since/--days` 变化
- 收件箱为空时立即返回，不产生任何文件与 API 调用

### 4.3 `fetch_by_id`（`pipeline/sources/arxiv.py` 新函数）

- 构造 `http://export.arxiv.org/api/query?id_list=id1,id2,...&max_results=N`
- 复用现有 `parse_atom` 解析、3.1s 礼貌限速与指数退避重试
- 冷启动规模（≤20）单请求即可，不做分页
- API 未返回的 id → 按失败处理，收件箱保留

### 4.4 处理管线（新模块 `pipeline/seeds.py`，`process_inbox` 为入口）

1. 读取并解析收件箱（§4.1）；空则返回
2. `fetch_by_id` 抓元数据（title/authors/abstract/url/version）
3. 账本去重：id 已在账本 → 跳过（移出收件箱，记入 digest 注意区"已入库，跳过"）
4. `stage1(client, items)` 批量调用：**保留**速览/三要素字段，**弃用**其 score——DeepSeek 按"当日新闻价值"打分与"用户钦定"语义冲突，种子一律 `score=9`
5. 逐篇全文获取，降级链：
   ```
   fetch_html(id) 成功 → extract_text 截断 120k
     ↓ 404/失败
   download_pdf(id) 成功（落 raw/arxiv/pdf/{处理日YYYY-MM}/{id}.pdf）
     + subprocess 调本机 docling convert → markdown → 截断 120k
     ↓ docling 不可用 / 超时 / 非零退出 / PDF 下载失败
   text=None → deep_dive 仅基于摘要，digest 该篇标注"全文不可达（仅摘要深挖）"
   ```
6. `deep_dive(client, ...)` 深挖（输入为全文文本或仅摘要）
7. 渲染并写入 seeds digest（§4.5）
8. `append_records` 写账本（§4.6），最后移除收件箱中成功条目，保留失败条目。顺序固定：digest → 账本 → 移除收件箱行（与 runner.py:99 的既有失败模式同理——中断时宁可整篇重试，也不留"已入库但无存档"的种子）

docling subprocess 细节：

- 存在性检查：`shutil.which("docling")`，None → 直接走摘要降级
- 调用：`docling convert {pdf_path} --to md -o {tmpdir}`，`timeout=300`（秒/篇），`capture_output=True`
- 输出文件名规则（stem 替换扩展名）在实现时以实际行为核对为准
- 成功后读取产出的 `.md`，复用 `extract_text` 的 120k 字符截断

### 4.5 seeds digest：`raw/seeds/YYYY-MM-DD.md`

- 结构与 `raw/daily/` 的高分深挖区同构：头部标题 + 收录统计行 + 逐篇 `### [分数] 标题`（作者/链接/PDF 路径/版本、速览、三要素、`<details>` 折叠深挖产出）+ 尾部待沉淀清单 + 注意区（跳过/失败/降级标注）
- 渲染复用 `digest.py` 的 `EntryView` / `render_digest` 机制（seed 篇构造 `EntryView(item, stage1, dive, pdf_path)`，与 runner.py:83 同构），必要的差异（标题行、注意区语义）通过参数或薄包装实现，不复制粘贴渲染代码
- **追加语义**：文件已存在 → 追加 `\n\n---\n\n## 追加批次 HH:MM（N 篇）\n\n` + 本批内容；已有内容永不重写
- 原子写：先写 `.md.tmp` 再 `os.replace`

### 4.6 账本

种子行示例：

```json
{"id": "arxiv:2305.03111", "date_seen": "2026-11-01", "score": 9, "status": "digested", "has_pdf": true, "version": "v2", "origin": "seed"}
```

- `score=9` 固定（≥ `deep_dive_threshold=8`，自动进入待沉淀提醒）
- 新增可选字段 `origin: "seed"`；daily 流水线写入的行不加该字段（缺省即 organic），`load_ledger` 按行宽容解析，天然兼容
- `has_pdf` 按下载实际结果；`version` 从 API 元数据取

### 4.7 清单梳理流程（会话层，不写代码）

1. Claude 按子方向（text-to-SQL 基准与方法、data agent 框架、LLM×数据工程、semantic layer 等）列候选，**只收 2022-01 及以后**
2. 用 Semantic Scholar API 核对引用量佐证"核心"地位——`SEMANTIC_SCHOLAR_API_KEY` 需用户补入 `.env`（当前 .env 尚无此变量；仅会话内 curl 使用，不进 pipeline 代码）
3. 用户删改确认 → 定稿 id 列表 → 一次性写入 `raw/inbox.txt` → 跑 `pipeline run`

## 5. 错误处理（沿用"digest 永远生成、单点失败不阻塞批次"哲学）

| 故障 | 行为 |
|---|---|
| 收件箱解析不了的行 | 保留原处，stderr 警告 + digest 注意区列出 |
| id 已在账本 | 跳过并移出收件箱，注意区说明"已入库" |
| API 未返回该 id | 按失败处理，收件箱保留 |
| HTML 与 PDF/docling 均失败 | 仅摘要深挖，digest 标注"全文不可达" |
| docling CLI 缺失/超时/非零退出 | 同上降级，不崩溃 |
| deep_dive 单篇失败 | 该篇标记失败，收件箱保留待重试，其余篇继续 |
| PDF 下载失败 | `has_pdf=false`，深挖走其余文本源 |
| 账本写入 | 现有 `append_records` 幂等去重 |

## 6. 明确不做（YAGNI）

- `config/seeds.yaml` 配置文件（账本即事实登记簿，避免第二真相源）
- launchd WatchPaths 自动触发（自触发循环风险，触发 1+2 已覆盖）
- 非 arxiv 来源（会议/期刊 only 文献）
- stage1 分数采信（钦定 score=9）
- Zotero / bib 导入
- 流水线对 2022-01 之前 id 的硬拒绝（时间下限只是梳理约束）

## 7. 测试计划（TDD，respx + tmp_repo fixture 现成）

1. 收件箱解析：URL/裸 id/带版本/垃圾行/注释/文件内去重
2. 已入库 id 跳过：账本预置该 id，断言跳过 + 从收件箱移除 + 注意区文案
3. `fetch_by_id`：mock arxiv API id_list 响应，断言 Item 构造与限速
4. 正常入库端到端：mock 全链路，断言 seeds digest 内容、账本行（score=9、origin=seed）
5. 同日追加：预置当日 seeds 文件，二次处理，断言已有内容未动 + 追加批次节存在
6. HTML 404 → docling 分支：mock fetch_html 404 + mock subprocess，断言全文来自 PDF
7. docling 不可用 → 摘要降级 + digest 标注
8. 单篇 deep_dive 失败 → 收件箱保留该行、其余篇正常入库
9. 空收件箱 / 文件不存在 → no-op，无文件产出
10. `run` CLI 消费 inbox 的集成测试（含"daily digest 已存在时不影响 inbox 处理"）

## 8. 文档与配置改动

- `CLAUDE.md`：§2 目录地图补 `raw/inbox.txt`、`raw/seeds/` 两行；新增"种子收件箱"一节（用法、触发、与 §4 ingest / §6 提醒的衔接），章节号顺延重排，文档内交叉引用同步更新
- `.gitignore`：加 `raw/inbox.txt`
- `pipeline/pyproject.toml`：**不变**（无新依赖）

## 9. 验收标准（冷启动场景）

1. 梳理确认后的 10–20 个 URL（均 ≥2022-01）写入 `raw/inbox.txt`
2. 跑一次 `uv run --project pipeline --env-file .env pipeline run`
3. 断言：`raw/seeds/当日.md` 含全部种子深挖内容；账本新增对应行（score=9、status=digested、origin=seed）；收件箱清空；`raw/arxiv/pdf/2026-11/` 有对应 PDF
4. 新开会话：§6 提醒报告 N 篇高分待沉淀 → 按 §4 ingest 正常建 wiki 页（零特判）
5. 幂等：再跑一次 `pipeline run`，无重复处理、无重复账本行、seeds 文件不被重写
