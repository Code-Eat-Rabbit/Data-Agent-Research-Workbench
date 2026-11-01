---
type: concept
title: schema-linking
created: 2026-11-01
---

## 定义

在生成 SQL 前从数据库 schema 中识别/筛选与问题相关的表、列（及值）的步骤，传统 text-to-SQL 流水线的核心组件。

## 当前认识

- 范式起点：[[2302.05965]]（RESDSQL）把排序式 schema linking 与骨架解析解耦，证明 linking 质量直接决定生成上限，成为后续流水线的默认组件。
- 鲁棒化阶段：[[2411.00073]]（RSL-SQL）做双向 linking（问题→schema 与 schema→问题）+ 完整/简化 schema 仲裁可回退，免微调 GPT-4o BIRD 67.2%；[[2405.07467]]（MCS-SQL）以多候选 + 选择吸收 linking 误差；[[2405.16755]]（CHESS）用上下文工程在超大 schema 上替代激进取舍。
- 正面挑战：[[2408.07702]]（Death of Schema Linking）论证当 schema 能整体放进上下文窗口时，强推理模型应**不过滤、教模型忽略噪声**（augmentation + correction + selection），BIRD EX 71.83% 排行榜第一；对较小/较旧模型 linking 仍有收益——结论与模型代际强耦合。
- 争议本质：过滤的假阴性代价（丢必要列）vs 上下文噪声鲁棒性（schema 塞得进时噪声可被强模型忽略）。评估口径（SLR/FPR，见 [[2408.07702]]）尚未统一。

## 关键论文

- [[2302.05965]] — RESDSQL：排序式 linking 与骨架解析解耦的开山之作
- [[2405.07467]] — MCS-SQL：schema 过滤 + 多候选选择的延续路线
- [[2405.16755]] — CHESS：超大 schema 上的上下文工程化 linking
- [[2411.00073]] — RSL-SQL：双向 linking + 仲裁回退的鲁棒化代表
- [[2408.07702]] — Death of Schema Linking："linking 已死"论点的正面陈述与实验

## 开放问题

- 结论收敛条件：模型代际 × schema 规模（超上下文的库 linking 退化为必要检索）
- linking 与语义层（[[semantic-layer]]）的分工：物理 schema 理解 vs 业务语义供给
- 企业超大 schema（BEAVER 场景，[[2409.02038]]：schema linking 错误占 35.2%）下两条路线的直接对比
- SLR/FPR 等指标未标准化，跨论文不可比
