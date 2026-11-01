---
type: concept
title: semantic-layer
created: 2026-11-01
---

## 定义

数据库之上的受控语义定义层（指标、维度、实体、业务术语的规范化定义），用于约束与生成分析查询，压缩 LLM 分析的幻觉空间。

## 当前认识

- 首个系统化证据来自 [[2608.26157]]（GROUND）：用治理语义定义（governed semantic definitions：指标/维度/实体三类）约束 LLM 企业分析生成，消除幻觉并保障数据安全；其基准把"治理幻觉"作为一阶评估维度（对照仅看执行准确率的 [[text-to-sql]] 基准传统）。
- 与 schema linking（[[schema-linking]]）互补：linking 路线教模型理解物理 schema，语义层路线直接供给业务语义定义——前者面向"查得对"，后者面向"口径对"。
- 与 [[ai-db-integration]]（TAG 扩容查询空间路线）形成"治理 vs 扩容"的合流方向：两者都主张超越裸 text-to-SQL。
- 企业级工作流基准（[[2411.07763]] Spider 2.0 含 DBT 语义层实践）是该方向在评测侧的具象化。

## 关键论文

- [[2608.26157]] — GROUND：治理语义定义约束企业分析的首个系统化基准与框架

## 开放问题

- 语义定义的维护成本与覆盖率：谁来写、谁来审、如何随业务演进
- 语义层供给 vs 端到端 schema 理解的收益边界（与 [[schema-linking]] 争议同构）
- 开源语义层标准（DBT metrics / Cube 等）与 LLM 生成的接法
