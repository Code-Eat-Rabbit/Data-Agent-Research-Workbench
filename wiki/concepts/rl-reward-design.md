---
type: concept
title: rl-reward-design
created: 2026-12-13
---

## 定义

用强化学习训练 text-to-SQL 模型时的奖励函数设计：奖励由哪些信号构成、对哪些错误类型敏感（或盲），以及 detector 噪声如何进入训练。

## 当前认识

- 核心概念来自 [[2611.29930]]：**Reward Error Sensitivity** RES(R,e)=|E[R|σ_e=1]−E[R|σ_e=0]| 衡量奖励对某类语义错误的区分力；**Reward Blindness 定理**证明 RES=0 时，以期望奖励为 baseline 的策略梯度对"含错/不含错"的查询给出相同 advantage——训练再久也不会有消除该类错误的系统信号。
- 据此得到的**既有奖励家族**盲区画像（signal-grounded 是本文提出的解法）：execution-only 奖励（SQL-R1 一系）对"不改变执行输出"的错误（子最优 join、冗余子查询、GROUP BY 误用）RES 恒为 0，BIRD-dev 上子最优 join 占 5.1–11.9% 查询；composite partial 奖励的 n-gram / schema linking 成分对 join topology、evidence 类错误无系统信号；graph matching 奖励看得见 join topology 却看不见外部 evidence 错误。
- 经验侧的成本-覆盖率发现：**数据库级检查**（9 个信号，约 30 ms/查询，0 次 LLM 调用）即可覆盖 45.5–59.6% 的语义错误，5 个 LLM 级信号约 500 ms 只再覆盖 19.2–29.6%——奖励设计应优先数据库信号，LLM 信号只补缺口。
- 建议的 signal-grounded 奖励形态：α·R_exec + 辅助项（predicate-validity、join-topology 的 Steiner 树匹配等），α≥0.5 且辅助权重之和 ≤1−α，各项按 detector precision 加权——噪声只能在正确查询之间重排，不会把错误查询排到正确查询之上。
- 证据强度需注意：全部结论来自理论 + 对四个**非 RL 训练**公开系统（Vanilla、DIN-SQL、MAC-SQL、CHESS）的错误画像 + 受控 GRPO 模拟，**没有端到端 RL 训练验证**；BIRD 没有错误类型 ground truth，RES 是依赖 SQLENS detector precision 的估计。被诊断的系统里 DIN-SQL（[[2304.11015]]）、MAC-SQL（[[2312.11242]]）、CHESS（[[2405.16755]]）在本 wiki 都有卡。
- 与 [[confidence-estimation]] 互补：同一套细粒度错误信号，训练时做奖励、部署时做置信度特征。

## 关键论文

- [[2611.29930]] — Reward Blindness：用 RES 与盲区定理把"奖励设计"与"策略梯度能否消除某类错误"直接挂钩，并给出数据库信号优先、按 precision 加权的奖励配方

## 开放问题

- signal-grounded 奖励在真实 RL 训练中的端到端收益（论文只有模拟）
- 细粒度错误 detector 的 precision 上限直接决定奖励质量；BIRD 等基准缺错误类型标注，RES 难以无偏估计
- 与 [[text-to-sql]] 主线的关系：强推理模型 + 可验证奖励（execution accuracy）是否已足够，还是必须引入语义错误信号
- 奖励盲区与 [[confidence-estimation]] 弃权点的联合设计：训练时修不掉的错误，部署时能否可靠识别
