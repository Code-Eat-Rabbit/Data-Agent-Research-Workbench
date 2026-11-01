---
type: concept
title: text-to-sparql
created: 2026-11-01
---

## 定义

自然语言 → SPARQL（知识图谱 / RDF 三元组库查询语言）的生成，[[text-to-sql]] 在图数据上的对应物。

## 当前认识

- [[2512.14277]]（SPARQL-LLM）给出 triplestore 无关的实时生成系统：few-shot 示例检索（5–10 个示例最优）+ schema 截断（DBpedia 截 25%），F1 较基线最高 +59%、快 27 倍、约 $0.01/问。
- 与关系库 text-to-SQL 的场景差异：KG schema 巨大且开放（无固定表结构），闭环世界假设不成立，**示例驱动比 schema 理解更有效**——与 [[schema-linking]] 争议形成有趣对照。
- 基准质量隐患：该文在 2025 年的参考查询中发现 11 处错误，提醒 KG 基准的黄金答案维护成本高。

## 关键论文

- [[2512.14277]] — SPARQL-LLM：实时、低成本、triplestore 无关的 SPARQL 生成系统

## 开放问题

- 跨 triplestore / 跨 KG 的泛化（示例库迁移成本）
- KG 基准黄金查询的质量控制
- 与 [[text-to-dsl]] 共享的受限语法生成经验能否互通
