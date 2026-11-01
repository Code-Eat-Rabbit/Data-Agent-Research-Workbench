---
type: concept
title: agent-benchmark
created: 2026-11-01
---

## 定义

评估 LLM / agent 在数据任务（查询生成、数据分析、科学发现）上的基准与评测方法学。

## 当前认识

- 清晰的难度阶梯：静态单查询（Spider 91.2% 饱和）→ 真实库值 + 外部知识（[[2305.03111]] BIRD，最强系统 ~73%）→ 企业级多步工作流（[[2411.07763]] Spider 2.0，21.3%）→ 开放式假设发现（[[2407.01725]] DiscoveryBench，HMS 仅 ~25%）。**任务越接近真实工作流，成功率断崖式下降**——这是数据 agent 研究的核心动机。
- 评测方法学要点：执行准确率 EX（BIRD，忽略行序）+ 有效效率 VES；agentic 场景则用多步成功率（Spider 2.0 SR）与 LLM 评审指标（DiscoveryBench 的 HMS：ctx_F1/var_F1/rel_acc）。
- 防泄漏设计成为标配：BIRD 隐藏测试集 + 官方 leaderboard；Spider 2.0 用企业真实（脱敏）工作流。
- 静态"问题+schema"输入与 agentic 动态探索（多轮交互、工具调用、自主探索库结构）是两代基准的分水岭。

## 关键论文

- [[2305.03111]] — BIRD：库值/知识/效率三维度的单查询基准，仍是方法论文的标准评测集
- [[2411.07763]] — Spider 2.0：企业级 agentic text-to-SQL 工作流基准，定义了新一代任务形态
- [[2407.01725]] — DiscoveryBench：把评测推到"从数据中自主提出并验证假设"的上游

## 开放问题

- LLM-as-judge（HMS 类指标）的可靠性与成本
- 语义等价 vs 执行结果等价（EX 的松紧）如何统一
- 基准迭代速度赶不上模型迭代（泄漏与过拟合），leaderboard 机制如何演进
- 后续待沉淀：InfiAgent-DABench（2401.05507）、DABstep（2506.23719）、InsightEval（2511.22884）、BEAVER（2409.02038）
