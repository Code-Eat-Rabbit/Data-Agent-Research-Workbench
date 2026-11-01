---
type: concept
title: ai-db-integration
created: 2026-11-01
---

## 定义

超越单点 NL→SQL 的 AI 与数据库深度融合范式：把语义推理、知识、模糊查询纳入数据库查询空间本身。

## 当前认识

- 起点论断来自 [[2408.14717]]（TAG）：text-to-SQL、RAG、pipelines 各自只覆盖 NL×DB 查询空间的一小块；TAG（Table-Augmented Generation）统一框架下，手写 TAG 管线总体 55% 准确率，而 text-to-SQL/RAG 基线 ≤20%（部分类别 0%）——**"text2SQL is not enough" 是有量化证据的方向性主张**。
- 与 [[text-to-sql]] 的关系：TAG 不是否定 text-to-SQL，而是把它定位为融合范式的一个特例；工程实现依托 LOTUS 等语义算子库。
- 相邻脉络：企业语义层/受控定义（[[2608.26157]] GROUND，见 [[semantic-layer]]）从"治理"角度逼近同一问题——用受控语义定义压缩幻觉空间，与 TAG 的"扩展查询空间"互补。
- 企业级 agentic 工作流（[[2411.07763]]）可视为该方向在评测侧的具象化。

## 关键论文

- [[2408.14717]] — TAG：给出"单点方法覆盖率不足"的系统量化，提出统一框架与基准

## 开放问题

- TAG 管线目前依赖手写/人工设计，自动合成 TAG 查询计划是关键缺口
- 语义算子（LOTUS）的优化与执行效率
- 语义层（治理路线）与 TAG（扩容路线）如何在工程上合流
