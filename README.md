# Data Agent Research Workbench

追踪数据分析智能体、Text-to-SQL、数据发现与清洗、语义层和数据库系统中的大模型研究。每天北京时间 10:23 起每小时检查并抓取 arXiv（当日已生成日报则跳过），按首次收录日期整理中文速览和深度分析。

[研究知识库](wiki/index.md) · [全部日报](raw/daily/) · [人工推荐](raw/seeds/) · [订阅配置](config/topics.yaml) · [贡献指南](CONTRIBUTING.md) · [采集状态](https://github.com/Code-Eat-Rabbit/Data-Agent-Research-Workbench/actions/workflows/daily.yml)

<!-- papers:start -->

**最近记录 · 2027-01-01**　新增 2 篇

| 累计收录 | 近 7 天新增 | 精选 ≥ 8 分 | Wiki 知识卡 |
|---:|---:|---:|---:|
| 97 | 10 | 40 | 41 |

## 研究知识库

[完整论文与主题索引](wiki/index.md)

**研究主题**

[agent-benchmark](wiki/concepts/agent-benchmark.md) · [agent-distillation](wiki/concepts/agent-distillation.md) · [ai-db-integration](wiki/concepts/ai-db-integration.md) · [Bottleneck Certificates](wiki/concepts/bottleneck-certificates.md) · [concept-bottleneck-model](wiki/concepts/concept-bottleneck-model.md) · [confidence-estimation](wiki/concepts/confidence-estimation.md) · [data-science-agent](wiki/concepts/data-science-agent.md) · [Formal Protocol Agent Governance](wiki/concepts/formal-protocol-agent-governance.md) · [Knowledge Representation Drift](wiki/concepts/knowledge-representation-drift.md) · [rl-reward-design](wiki/concepts/rl-reward-design.md) · [schema-linking](wiki/concepts/schema-linking.md) · [semantic-layer](wiki/concepts/semantic-layer.md) · [SQL 写入忠实性验证](wiki/concepts/sql-write-faithfulness.md) · [text-to-dsl](wiki/concepts/text-to-dsl.md) · [text-to-sparql](wiki/concepts/text-to-sparql.md) · [text-to-SQL](wiki/concepts/text-to-sql.md)

**最近整理的论文**

- [ProtoGuard: Safe and Token-Efficient LLM Agent Interaction Through Formal Protocols](wiki/papers/2612.48936.md)
- [BenchSage: Building Executable Agent Benchmarks from Plain-Language Requests](wiki/papers/2612.40707.md)
- [Bottleneck Certificates: Counterfactual Distillation for Readiness-Aware Long-Horizon LLM Agents](wiki/papers/2612.38589.md)
- [PRISM-DS: Closing the Task-Profile-to-Skill Loop for Data-Science Agents](wiki/papers/2612.27692.md)
- [Certified Wrong: How Knowledge Representation Shapes Cost and Silent Failure Under Drift](wiki/papers/2612.23811.md)

## 每日论文更新

### 2027-01-01 · 新增 2 篇 · 精选 1 篇

[日报](raw/daily/2027-01-01.md)

**★ 8/10** · ProtoGuard: Safe and Token-Efficient LLM Agent Interaction Through Formal Protocols · [arXiv](https://arxiv.org/abs/2612.48936) · [Wiki 分析](wiki/papers/2612.48936.md)

提出ProtoGuard框架，用形式化协议和运行时治理保障LLM智能体团队交互安全，大幅提升目标完成率并降低时间和token成本。

<details><summary>其他论文与未评分条目（1 篇）</summary>

- 5/10 · Executable Financial Reasoning in the FinReason Cup: Program Induction and Rule-Based Audit Verification · [arXiv](https://arxiv.org/abs/2612.49058) · [Wiki 速览](wiki/papers/digests/2612.49058.md) — 提出一个无需语言模型预测的金融推理管道，用程序归纳和规则审计求解模板生成基准，并在FinReason Cup中取得高排名，同时揭示巧合拟合问题。

</details>

### 2026-12-31 · 新增 2 篇 · 精选 0 篇

[日报](raw/daily/2026-12-31.md)

| 评分 | 论文 | 研究结论 |
|---|---|---|
| 7 | Derivation-SQL: A Cost-Effective Graph-Based Framework for Text-to-SQL · [arXiv](https://arxiv.org/abs/2612.46600) · [Wiki 速览](wiki/papers/digests/2612.46600.md) | 在BIRD和Spider上以低token消耗取得有竞争力执行准确率，GPT-4o下BIRD-Dev达72.56%，token使用不到其他代表性方法一半。 |
| 6 | CoEMA: A Self-Evolving Online Data Agent for Continuous Model Adaptation · [arXiv](https://arxiv.org/abs/2612.45872) · [Wiki 速览](wiki/papers/digests/2612.45872.md) | 实验表明CoEMA取得最佳平均准确率，并学到可迁移的适应技能，能泛化到训练未见过的漂移模式。 |

### 2026-12-30 · 新增 2 篇 · 精选 0 篇

[日报](raw/daily/2026-12-30.md)

| 评分 | 论文 | 研究结论 |
|---|---|---|
| 7 | AHA: Multi-agent Adversarial Hypothesis Audit for AI-Generated Text Detection · [arXiv](https://arxiv.org/abs/2612.44501) · [Wiki 速览](wiki/papers/digests/2612.44501.md) | AHA 在四个基准上平均准确率相对提升 15.77%，修正 46.94% 错误初始判断且保留 94.66% 正确预测。 |
| 7 | Programmatic Reasoning with Structural Schema: A Unified Framework for Multi-Table Inference · [arXiv](https://arxiv.org/abs/2612.44086) · [Wiki 速览](wiki/papers/digests/2612.44086.md) | 在单表和多表基准上的实验表明 StrucTab-R1 有效（摘要截断，具体指标未给出）。 |

### 2026-12-26 · 新增 4 篇 · 精选 1 篇

[日报](raw/daily/2026-12-26.md)

**★ 8/10** · BenchSage: Building Executable Agent Benchmarks from Plain-Language Requests · [arXiv](https://arxiv.org/abs/2612.40707) · [Wiki 分析](wiki/papers/2612.40707.md)

BenchSage自动将自然语言需求转化为可执行且经过验证的AI Agent基准，通过技能库与四角色流水线提高区分度和可靠性。

| 评分 | 论文 | 研究结论 |
|---|---|---|
| 7 | Right Rows, Wrong Rule? Testing Text-to-SQL Filters by Recombining Observed Values · [arXiv](https://arxiv.org/abs/2612.41206) · [Wiki 速览](wiki/papers/digests/2612.41206.md) | 在WikiSQL上，多数问题仅需中位2个额外行，发现了348个预测不一致，其中80个过滤条件接受额外行；随机采样会漏掉近九成此类错误。 |
| 7 | Text-to-SQL, Chain-of-Thought, graph-based reasoning, semantic parsing · [arXiv](https://arxiv.org/abs/2612.40646) · [Wiki 速览](wiki/papers/digests/2612.40646.md) | 在Spider、两个鲁棒性变体和BIRD上，基于T5实现的iCoT-SQL相比现有线性和图方法取得一致性能提升。 |
| 7 | Taming Topological Hallucinations in Text-to-SQL via Structural Risk Preference Optimization · [arXiv](https://arxiv.org/abs/2612.40621) · [Wiki 速览](wiki/papers/digests/2612.40621.md) | RM-DPO在BIRD、Spider及三个Spider变体上，基于多种主干模型验证了其抑制拓扑幻觉的有效性。 |

### 2026-12-25 · 新增 4 篇 · 精选 1 篇

[日报](raw/daily/2026-12-25.md)

**★ 8/10** · Bottleneck Certificates: Counterfactual Distillation for Readiness-Aware Long-Horizon LLM Agents · [arXiv](https://arxiv.org/abs/2612.38589) · [Wiki 分析](wiki/papers/2612.38589.md)

提出瓶颈证书与反事实蒸馏方法，通过教导语言智能体在前提条件满足后再行动来提高长时程任务成功率并减少过早承诺。

| 评分 | 论文 | 研究结论 |
|---|---|---|
| 7 | FRED-SemBench: Evaluating Semantic Reliability in LLM Access to Macroeconomic Data · [arXiv](https://arxiv.org/abs/2612.38919) · [Wiki 速览](wiki/papers/digests/2612.38919.md) | Iris在其声明支持集内保留数值收益、恢复澄清行为并达到最强严格准确率，表明检索与澄清的权衡并非数据访问固有。 |
| 7 | Agentic Sentinel: A Digital Immunity Framework for Detecting and Correcting Intent Drift in LLM Agents · [arXiv](https://arxiv.org/abs/2612.38804) · [Wiki 速览](wiki/papers/digests/2612.38804.md) | 在专有企业代理、研究代理和标准基准上的评估表明，该框架能在偏离目标动作进入交付物之前实现恢复。 |
| 7 | Is the Model to Blame? Auditing Column Errors in Text-to-SQL · [arXiv](https://arxiv.org/abs/2612.38201) · [Wiki 速览](wiki/papers/digests/2612.38201.md) | 61.2%的列替换源于歧义，且在植入歧义的基准上审计很少归咎模型，说明传统错误分析高估了模型错误。 |

### 2026-12-23 · 新增 5 篇 · 精选 0 篇

[日报](raw/daily/2026-12-23.md)

| 评分 | 论文 | 研究结论 |
|---|---|---|
| 7 | Provenance-Verified Training Signals for Executable Table Reasoning · [arXiv](https://arxiv.org/abs/2612.37298) · [Wiki 速览](wiki/papers/digests/2612.37298.md) | 在多个可执行表格推理数据集上一致提升答案准确率，证明执行溯源作为监督信号有效。 |
| 7 | BridgeSQL: Bridging the Synthesis-Execution Gap in Text-to-SQL with Execution-Grounded Data Curation · [arXiv](https://arxiv.org/abs/2612.36467) · [Wiki 速览](wiki/papers/digests/2612.36467.md) | 仅用48k数据在7B模型上跨七个基准平均执行准确率达60.1%，超过2.5M数据基线，RLVR进一步提升至61.7%。 |
| 7 | LEAH: Jointly Training LLM Agents to Act and Revise Their Harness · [arXiv](https://arxiv.org/abs/2612.36154) · [Wiki 速览](wiki/papers/digests/2612.36154.md) | 在ALFWorld、AppWorld、MedAgentGym上均超过固定harness和联合训练基线，模型与harness协同适应。 |
| 7 | Formalizing the Babylonian Talmud: Two-Layer Kernel Verification and Multi-Pass Consensus Across an Entire Legal Corpus · [arXiv](https://arxiv.org/abs/2612.35870) · [Wiki 速览](wiki/papers/digests/2612.35870.md) | 完成全部37篇塔木德的形式化，发现开放链接图结构异常，编译3000多条共识定理。 |

<details><summary>其他论文与未评分条目（1 篇）</summary>

- 4/10 · Mi:dm K 3.0 Pro: From Intelligence to Action - Efficient AI for Korean Enterprises · [arXiv](https://arxiv.org/abs/2612.37199) · [Wiki 速览](wiki/papers/digests/2612.37199.md) — 韩国KT发布企业级基础模型Mi:dm K 3.0 Pro，支持256K上下文与工具调用，专注韩语复杂任务和智能体能力。

</details>

### 2026-12-18 · 新增 4 篇 · 精选 1 篇

[日报](raw/daily/2026-12-18.md)

**★ 8/10** · PRISM-DS: Closing the Task-Profile-to-Skill Loop for Data-Science Agents · [arXiv](https://arxiv.org/abs/2612.27692) · [Wiki 分析](wiki/papers/2612.27692.md)

PRISM-DS 通过任务画像与技能检索闭环，显著提升数据科学智能体在 DSBench 等基准上的性能。

| 评分 | 论文 | 研究结论 |
|---|---|---|
| 7 | AI-Powered Text-to-SQL System for Large Databases · [arXiv](https://arxiv.org/abs/2612.28376) · [Wiki 速览](wiki/papers/digests/2612.28376.md) | 在 50 题评测集上，训练后的 SLM 达到 92% 表选择准确率和 98% 规则合规率，与托管前沿 LLM 基线关键指标持平，训练成本仅约 1-2 美元。 |
| 6 | Semantics over structure - on the importance of Grounding Concept Embeddings · [arXiv](https://arxiv.org/abs/2612.26993) · [Wiki 速览](wiki/papers/digests/2612.26993.md) | KGE 可重造真实与 scrambled 世界的几何属性，但 KGE 与 LLM 嵌入的对齐依赖于底层图的语义完整性，表明 curated KG 可作为可检查、可编辑的语义层，用于修正 LLM 表征。 |

<details><summary>其他论文与未评分条目（1 篇）</summary>

- 5/10 · An Email-Based Marine Data-Science Agent · [arXiv](https://arxiv.org/abs/2612.26727) · [Wiki 速览](wiki/papers/digests/2612.26727.md) — 通过邮件接口的海洋数据科学智能体在七周试点中处理 143/144 个请求，证明开放数据低风险测试的可行性。

</details>

## 历史归档

[2027-01](archive/2027-01.md) · [2026-12](archive/2026-12.md) · [2026-11](archive/2026-11.md) · [2026-10](archive/2026-10.md)

<!-- papers:end -->

## 如何阅读

评分反映模型对研究方向的相关性判断。历史人工补录使用固定 9 分，新补录使用模型评分。精选论文优先分析 HTML 全文，获取失败时注明仅基于摘要。重要实验数字请核对原文。

近七天按最新归档日期计算。首页展示最近七个有新增的日期，空日报与历史采集异常可在月度归档中查看。运行失败时保留上次发布的首页，请查看 Actions 日志。

## 部署与本地运行

1. 在 GitHub 仓库的 Settings → Secrets and variables → Actions → Secrets 添加仓库密钥 `DEEPSEEK_API_KEY`。切换接口或模型时，在同一页的 Variables → New repository variable 设置 `DEEPSEEK_API_URL` 或 `DEEPSEEK_API_MODEL`。未设置时分别使用 `https://api.deepseek.com` 和 `deepseek-chat`。请勿提交本地 `.env`。
2. 启用 Actions，确认工作流有权写入 `main`。在 Actions → Daily papers 选择 Run workflow，检查日报和首页提交。成功后再停用旧的本机任务，避免重复计费。
3. 使用 Python 3.12+ 与 uv。在仓库根目录执行以下命令。

```bash
uv sync --project pipeline --locked
uv run --project pipeline --locked pytest pipeline/tests
uv run --project pipeline --locked pipeline check
uv run --project pipeline --locked pipeline readme
uv run --project pipeline --locked --env-file .env pipeline run
uv run --project pipeline --locked --env-file .env pipeline backfill --days 3
```

`check` 离线校验，`readme` 离线重建索引、账本状态、首页和月度归档。采集和回填会调用模型。默认窗口为三天，连续失败超过窗口时用 `backfill` 补漏。同日重跑只追加新论文。推送冲突时从最新主分支重新运行，避免强制推送。
