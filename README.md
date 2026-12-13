# Data Agent Research Workbench

追踪数据分析智能体、Text-to-SQL、数据发现与清洗、语义层和数据库系统中的大模型研究。每天北京时间 10:30 计划抓取 arXiv，按首次收录日期整理中文速览和深度分析。

[研究知识库](wiki/index.md) · [全部日报](raw/daily/) · [人工推荐](raw/seeds/) · [订阅配置](config/topics.yaml) · [贡献指南](CONTRIBUTING.md) · [采集状态](https://github.com/Code-Eat-Rabbit/Data-Agent-Research-Workbench/actions/workflows/daily.yml)

<!-- papers:start -->

**最近记录 · 2026-12-13**　新增 0 篇

| 累计收录 | 近 7 天新增 | 精选 ≥ 8 分 | Wiki 知识卡 |
|---:|---:|---:|---:|
| 65 | 6 | 34 | 34 |

## 研究知识库

[完整论文与主题索引](wiki/index.md)

**研究主题**

[agent-benchmark](wiki/concepts/agent-benchmark.md) · [agent-distillation](wiki/concepts/agent-distillation.md) · [ai-db-integration](wiki/concepts/ai-db-integration.md) · [concept-bottleneck-model](wiki/concepts/concept-bottleneck-model.md) · [confidence-estimation](wiki/concepts/confidence-estimation.md) · [data-science-agent](wiki/concepts/data-science-agent.md) · [rl-reward-design](wiki/concepts/rl-reward-design.md) · [schema-linking](wiki/concepts/schema-linking.md) · [semantic-layer](wiki/concepts/semantic-layer.md) · [text-to-dsl](wiki/concepts/text-to-dsl.md) · [text-to-sparql](wiki/concepts/text-to-sparql.md) · [text-to-SQL](wiki/concepts/text-to-sql.md)

**最近整理的论文**

- [Building a Contract-Guided Agent for Big Data at ByteDance: Evidence, Plans, and Verified Outcomes](wiki/papers/2612.10222.md)
- [What's in the Bottle? A Survey and Roadmap of Concept Bottleneck Models](wiki/papers/2612.01077.md)
- [Know When to Abstain: Conformal Confidence Estimation for Text-to-SQL](wiki/papers/2611.31190.md)
- [Reward Blindness: A Theoretical Framework for Diagnosing Reinforcement Learning Reward Limitations in Text-to-SQL](wiki/papers/2611.29930.md)
- [Living Context Graphs: Continual Semantic Learning for Enterprise Data Reasoning](wiki/papers/2611.20976.md)

## 每日论文更新

### 2026-12-10 · 新增 3 篇 · 精选 0 篇

[日报](raw/daily/2026-12-10.md)

<details><summary>其他论文与未评分条目（3 篇）</summary>

- 未评分 · Verified Automation of Input/Output Logics with Constraints and Norm Preferences · [arXiv](https://arxiv.org/abs/2612.14040) · [Wiki 摘要](wiki/papers/digests/2612.14040.md)
- 未评分 · MariBench: Benchmarking LLM Agents for Maritime Operational Judgment over Raw AIS Data · [arXiv](https://arxiv.org/abs/2612.12986) · [Wiki 摘要](wiki/papers/digests/2612.12986.md)
- 未评分 · Recoverable Context Compression for Long-Horizon LLM Agents · [arXiv](https://arxiv.org/abs/2612.12493) · [Wiki 摘要](wiki/papers/digests/2612.12493.md)

</details>

### 2026-12-09 · 新增 3 篇 · 精选 1 篇

[日报](raw/daily/2026-12-09.md)

**★ 8/10** · Building a Contract-Guided Agent for Big Data at ByteDance: Evidence, Plans, and Verified Outcomes · [arXiv](https://arxiv.org/abs/2612.10222) · [Wiki 分析](wiki/papers/2612.10222.md)

介绍字节跳动部署的合同引导大数据智能体，通过证据、计划和结果合同及 Pacta DSL 提升诊断准确性和任务闭环验证。

| 评分 | 论文 | 研究结论 |
|---|---|---|
| 7 | Credit Without Context: Rethinking Execution Accuracy in Retrieval-Augmented Text-to-SQL · [arXiv](https://arxiv.org/abs/2612.11688) · [Wiki 速览](wiki/papers/digests/2612.11688.md) | GEX 与复现基准的误差约 1 点，对检索策略效应估计的平均绝对误差仅 1.2 点，优于 EX 的 4.9 点。 |
| 7 | OntologyBench: Benchmarking How Agents Construct, Utilize, and Refine Ontologies for Enterprise Data · [arXiv](https://arxiv.org/abs/2612.10226) · [Wiki 速览](wiki/papers/digests/2612.10226.md) | 黄金本体使每个求解器提升 8.2-13.2 点，但自动构建本体最高客观分 0.59 且下游无显著收益，物理质量和连接精度低时产生负迁移。 |

### 2026-12-05 · 新增 2 篇 · 精选 0 篇

[日报](raw/daily/2026-12-05.md)

| 评分 | 论文 | 研究结论 |
|---|---|---|
| 7 | SQLConsensus: Confidence Estimation in Text-to-SQL from Structural and Execution Agreement · [arXiv](https://arxiv.org/abs/2612.05176) · [Wiki 速览](wiki/papers/digests/2612.05176.md) | 在四个 LLM、两个通用和一个临床基准上，SQLConsensus 平均将 AUROC 比最强基线提高 7.0 个点，在 16 个设置中 14 个高置信度查询中错误最少。 |
| 7 | MuddleBench: Benchmarking LLM Agents Across Surface Ambiguity and Information Completeness · [arXiv](https://arxiv.org/abs/2612.05041) · [Wiki 速览](wiki/papers/digests/2612.05041.md) | 14 个开源模型的决策对表面歧义不敏感，但在信息缺失时往往不提问就行动；在四种匹配版本上微调可大幅消除该失败。 |

### 2026-12-04 · 新增 1 篇 · 精选 0 篇

[日报](raw/daily/2026-12-04.md)

| 评分 | 论文 | 研究结论 |
|---|---|---|
| 7 | When Small Tool-Using Agents Flag a Corrupted Result Yet Act On It:A Knowledge--Action Gap on Tabular and SQL Tools · [arXiv](https://arxiv.org/abs/2612.04866) · [Wiki 速览](wiki/papers/digests/2612.04866.md) | 几乎全部模型和任务组合均出现知识-行动差距，表格问答最严重，算术任务不存在；差距随模型规模缩小但未消失，且被忽略的损坏信号仍可从模型残差流中线性解码。 |

### 2026-12-03 · 新增 3 篇 · 精选 1 篇

[日报](raw/daily/2026-12-03.md)

**★ 8/10** · What's in the Bottle? A Survey and Roadmap of Concept Bottleneck Models · [arXiv](https://arxiv.org/abs/2612.01077) · [Wiki 分析](wiki/papers/2612.01077.md)

系统综述了概念瓶颈模型的研究现状、挑战与未来方向，并提出统一分类法。

| 评分 | 论文 | 研究结论 |
|---|---|---|
| 7 | From Enterprise Pipelines to Agent Context: Distilling Compact Models for Schema Lineage · [arXiv](https://arxiv.org/abs/2612.00941) · [Wiki 速览](wiki/papers/digests/2612.00941.md) | 7B 模型达到 GPT-4o 级别的 pipeline-macro SLiCE，且提供 lineage 给 text-to-SQL 智能体后执行准确率从 27.4% 提升至 75.0%。 |

<details><summary>其他论文与未评分条目（1 篇）</summary>

- 5/10 · SmartGridBench: MCP-Based Industrial Agent Benchmarking for Smart Grid Transformer Operations · [arXiv](https://arxiv.org/abs/2612.00963) · [Wiki 速览](wiki/papers/digests/2612.00963.md) — 提出 SmartGridBench，用于评估智能电网变压器运维中基于 MCP 的工业智能体。

</details>

### 2026-11-27 · 新增 3 篇 · 精选 0 篇

[日报](raw/daily/2026-11-27.md)

| 评分 | 论文 | 研究结论 |
|---|---|---|
| 7 | An Information-Theoretic Analysis of Information Hiding in Semantic Communication · [arXiv](https://arxiv.org/abs/2611.34550) · [Wiki 速览](wiki/papers/digests/2611.34550.md) | 给出单字母容量公式，证明可达性与逆定理，并表明语义隐藏容量与经典容量存在端点夹逼关系。 |
| 7 | Single-Database Rewards Are Hackable: Counterfactual Execution for Trustworthy Text-to-SQL RL · [arXiv](https://arxiv.org/abs/2611.34363) · [Wiki 速览](wiki/papers/digests/2611.34363.md) | 严格形式显著降低错误奖励和奖励黑客比例且不误拒正确查询，但均值形式在训练中未提升域内准确率，Spider上提升1.6分。 |

<details><summary>其他论文与未评分条目（1 篇）</summary>

- 5/10 · Data Agents Need a Map: Evolving, Demand-Driven Knowledge of Large Collections · [arXiv](https://arxiv.org/abs/2611.33763) · [Wiki 速览](wiki/papers/digests/2611.33763.md) — 提出构建持续演化的语义地图（atlas）来持久化数据代理工作流所需知识。

</details>

### 2026-11-26 · 新增 3 篇 · 精选 0 篇

[日报](raw/daily/2026-11-26.md)

| 评分 | 论文 | 研究结论 |
|---|---|---|
| 7 | RubikSQL-HB: Agentic Text-to-SQL with Knowledge in the Loop · [arXiv](https://arxiv.org/abs/2611.32772) · [Wiki 速览](wiki/papers/digests/2611.32772.md) | 在BIRD Mini-Dev上达到75.2%执行准确率，超过选择基线和投票，证明知识接口和裁决有效。 |
| 7 | A Text-to-SQL Benchmark for Official Statistics · [arXiv](https://arxiv.org/abs/2611.32646) · [Wiki 速览](wiki/papers/digests/2611.32646.md) | 评估多种最先进LLM发现它们难以正确回答，表明该基准具有挑战性，需要外部知识。 |
| 7 | TableRouter: Query-Aware Evidence Construction for Long-Table Question Answering · [arXiv](https://arxiv.org/abs/2611.32006) · [Wiki 速览](wiki/papers/digests/2611.32006.md) | 在多个LLM和基准上优于基线，准确率提升1.2-18.3点，FLOPs减少77-95%，证明信息表示重要性。 |

## 历史归档

[2026-12](archive/2026-12.md) · [2026-11](archive/2026-11.md) · [2026-10](archive/2026-10.md)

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
