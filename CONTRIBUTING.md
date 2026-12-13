# 贡献指南

从最新的 `main` 创建分支，每个 PR 聚焦一件事。可在 GitHub 网页编辑文件，选择新建分支并提交 PR。填写模板，等待 Validate contributions 通过后由维护者核对原文并合并。建议将 validate 设为人工贡献的必需检查，同时确保自动发布仍有权写入主分支。

| 目的 | 修改位置 | PR 标题示例 |
|---|---|---|
| 补录遗漏论文 | `config/seeds.yaml` | `seed: add arxiv:2305.03111` |
| 增加知识卡 | `wiki/papers/<id>.md` | `wiki: ingest arxiv:2612.10222` |
| 更正分析 | 对应日报、推荐存档或知识卡 | `fix: correct results for arxiv:2612.10222` |
| 调整订阅 | `config/topics.yaml` | `config: update text-to-sql keywords` |

## 补录

首次将 `papers: []` 替换为下列结构，之后只在列表末尾追加。ID 使用带引号的裸编号，理由说明与研究方向的关系。

```yaml
papers:
  - id: "2305.03111"
    reason: BIRD 提供跨数据库的真实数据评测基准
```

合并后自动按 ID 去重。新论文抓取元数据、评分并深挖，失败条目在下次运行重试。已经入账的论文不重复分析。历史补录保留在 `raw/seeds/`，无需重新登记。新补录完成后再单独提交知识卡。

## 知识卡

仅为已有归档的论文建卡。参考 [示例](wiki/papers/2612.10222.md)，文件名、ID、归档来源和原文应一致。评分沿用账本。所有主题都应有对应页面。

```markdown
---
type: paper
title: "论文完整标题"
arxiv_id: "2612.10222"
source: arxiv
score: 8
date_ingested: 2026-12-13
url: https://arxiv.org/abs/2612.10222
sources: [raw/daily/2026-12-09.md]
concepts: ["[[text-to-sql]]", "[[semantic-layer]]"]
---

## TL;DR
## 问题
## 方法管线
## 关键设计选择
## 实验
## 复现要点
## 与相关工作的差异
## 局限
## 链接
```

写清数据集、指标、基线、适用条件和局限，区分论文结论与个人判断。仅有摘要时注明材料范围，未知项注明未披露。更正日报时保留标题层级、分数、原文链接和表格结构，在 PR 说明中给出依据。

## 研究主题及自动同步

新主题使用 `wiki/concepts/<slug>.md`，slug 仅用小写英文字母、数字和连字符。参照 [示例](wiki/concepts/text-to-sql.md)，YAML 头部包含 `type: concept`、`title` 和 `created`。依次保留「定义」「当前认识」「关键论文」「开放问题」四个二级标题。

论文卡的 concepts 决定归属。关键论文区可留空，合并后自动补齐，也可编辑 `- [[2612.10222]] — 一句话说明价值`。移除主题关联时同步检查并删除对应评语，避免误删人工分析。主题综述和开放问题由贡献者维护。

无需提交自动生成的 README 区块、月度归档、Wiki 索引、`wiki/papers/digests/` 速览和账本。更正速览请修改对应日报或推荐存档，新增整理后的知识卡请提交到 `wiki/papers/<id>.md`。合并后检查 Maintain research 的结果。旧的 wiki/log.md 仅留作历史记录，新变更以 Git 提交和 PR 为准。

本地验证命令见 [README](README.md)。PR 检查无模型密钥，离线运行。若合并后的网络任务失败，可手动重跑 Maintain research。
