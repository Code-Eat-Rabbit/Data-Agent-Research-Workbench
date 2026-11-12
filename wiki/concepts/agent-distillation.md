---
type: concept
title: agent-distillation
created: 2026-11-12
---

## 定义

把大型 teacher LLM 的智能体轨迹（思维、动作、观察）蒸馏进小型 student 模型的技术与研究线（AgentTuning / Agent-FLAN / FireAct 一系）。

## 当前认识

2026-11 的系统干预研究（[[2611.05709]]）表明：thought 监督常常冗余，其价值取决于动作文本的**披露度**——thought 信息是否已被 action 携带。高披露动作（自然语言命令、搜索 query）下 action-only 蒸馏几乎不掉点且省 token；低披露动作（匿名符号程序）下 thought 才不可省，或先对动作做语义化（语义变量命名）即可恢复性能。

对 data agent 训练的含义：若 agent 动作本身是语义载体（生成 SQL / Python / DSL），思维链监督大概率可省；若动作是符号化中间表示，要么保留 thought，要么把动作语义化。

## 关键论文

- [[2611.05709]] — 首次系统解耦 thought/action 监督，用"披露度"框架解释思维监督的条件必要性

## 开放问题

- 披露度的连续量化（当前只有二元划分）
- 失败轨迹 / 纠错轨迹在蒸馏中的价值
- 多模态与复杂交互环境下的泛化
- thought 长度、风格、推理深度对蒸馏的影响
