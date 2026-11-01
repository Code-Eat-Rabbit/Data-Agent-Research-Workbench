---
type: concept
title: text-to-SQL
created: 2026-11-01
---

## 定义

自然语言问题 → 可执行 SQL 查询的自动生成，是数据分析 agent 与数据库交互的核心能力底座。

## 当前认识

- 方法演进主线：端到端微调（T5 时代）→ **分解式提示工程**（DIN-SQL：schema linking / 分类 / 生成 / 自纠错四段）→ **多智能体协作**（MAC-SQL：Decomposer / Selector / Refiner 分工）→ agent 化全工作流。综述 [[2410.06011]] 给出"通用五段管线 × 四类训练策略"的分类框架。
- 基准演进刻画能力边界：Spider 单查询已饱和（DIN-SQL 85.3%），但 [[2305.03111]]（BIRD）揭示**数据库值理解 + 外部知识**是真实瓶颈（ChatGPT 40.08% vs 人类 92.96%）；[[2411.07763]]（Spider 2.0）进一步表明企业级多步工作流（多查询、DBT、多方言、超大 schema）上最强 agent 仅 21.3%。
- 错误源长期集中在：schema linking、数据库内容误解、知识证据误解（BIRD 错误分析）；Spider 2.0 下游则转为查询规划为主。
- 效率维度被 BIRD 的 VES 指标正式纳入评分，"答对"之外开始要求"跑得快"。

## 关键论文

- [[2304.11015]] — DIN-SQL：分解式 in-context learning + 自纠错的代表，Spider 提示工程路线的标杆
- [[2312.11242]] — MAC-SQL：多智能体协作路线的代表，BIRD 上长期 SOTA 级系统
- [[2305.03111]] — BIRD：把库值理解/外部知识/SQL 效率带入评测的第一手证据
- [[2411.07763]] — Spider 2.0：宣告单查询基准饱和、企业级 agentic 工作流成为新前线
- [[2410.06011]] — 综述：方法谱系与基准/指标全景的分类框架

## 开放问题

- schema linking 在强推理模型时代是否仍是必要模块（"Death of Schema Linking" 论点，待沉淀 arxiv:2408.07702）
- 多方言（BigQuery/Snowflake）、项目级代码库（DBT）场景的泛化
- 语义层/受控定义能否替代端到端 schema 理解（见 [[ai-db-integration]]）
- 生成效率（VES）与语义正确性的联合优化
