---
type: concept
title: "Knowledge Representation Drift"
created: 2026-12-16
---

## 定义

研究在操作规则易变、策略漂移（policy drift）环境下，不同知识表示形式（如 prose、Python checker、answer-set programming、RDF/SHACL）如何影响智能体的准确性、更新成本和静默失败（如 verifier complacency、alarm rubber-stamping），并评估漂移防护机制（passive staleness gate、active assertion gate）的有效性。

## 当前认识

- 规则内容决定准确性（不同表示下 audited accuracy 差异可达 +11.5 点），而表示形式主导维护成本和更新 token 消耗。
- Python 表示在输入 token 上比 prose 减少 34%；RDF/SHACL 的更新 token 和回答时间分别是 Python 的 1.9 倍和 6.0 倍。
- 形式化验证器（如 Python checker、ASP、RDF/SHACL）本身可能过时，若不配合实时检查会引入新的行为失效面，导致静默失败（如禁用部件进入计划且无标志）。
- 被动 staleness gate（元数据摘要）和主动 assertion gate（live invariant check）能在一定程度上将漂移检测转化为修复，但警报橡皮图章（重签无效警报）仍是未解决的失败模式。

## 关键论文

- [[2612.23811]] — 该论文为知识表示漂移研究提供了首个系统对比实验，揭示表示形式对成本和静默失败的非对称影响，为后续防护机制设计奠定实证基础。

## 开放问题

- 这些发现在其他模型家族（除 gpt-5.6-luna 外）和更真实的企业环境中是否仍然成立？
- 如何设计更鲁棒的漂移防护机制，以应对更复杂的规则变化模式（如跨组织 schema 对齐、深度本体推理）？
- 警报橡皮图章现象的心理和机制根源是什么？如何通过提示或交互设计加以缓解？
- 知识表示与模型预训练流畅度之间的交互（例如 Python 更受青睐）是否掩盖了表示的固有优劣？
