"""分层 digest 渲染：高分展开 / 中分表格 / 低分折叠 / 尾部待沉淀清单。"""

from dataclasses import dataclass

from .enrich import DeepDive, Stage1
from .sources.base import Item

MID_FLOOR = 6


@dataclass
class EntryView:
    item: Item
    stage1: Stage1 | None
    dive: DeepDive | None


def _join_list(value) -> str:
    if isinstance(value, str):
        return value or "—"
    if isinstance(value, (list, tuple)):
        return "；".join(str(x) for x in value) or "—"
    return "—"


def _fmt_setup(setup) -> str:
    if isinstance(setup, dict):
        return "；".join(f"{k}: {v}" for k, v in setup.items()) or "—"
    if isinstance(setup, str):
        return setup or "—"
    return "—"


def _val(text: str) -> str:
    return text if text else "—"


def _cell(value) -> str:
    """表格单元格转义：| 会破坏 Markdown 表格结构，换行会断行。"""
    return str(value).replace("|", "\\|").replace("\n", " ") or "—"


def render_digest(date_str: str, views: list[EntryView], deep_threshold: int,
                  note: str | None = None, title: str | None = None, *, seeds: bool = False) -> str:
    """title：None=默认日报标题；具体字符串=自定义标题；""=省略标题行（追加批次用）。"""
    high = [v for v in views if v.stage1 and (seeds or v.stage1.score >= deep_threshold)]
    mid = [] if seeds else [v for v in views if v.stage1 and MID_FLOOR <= v.stage1.score < deep_threshold]
    low = [] if seeds else [v for v in views if not v.stage1 or v.stage1.score < min(MID_FLOOR, deep_threshold)]

    if title is None:
        title = f"# arXiv 日报 · {date_str}"
    lines: list[str] = []
    if title:
        lines += [title, ""]
    if not seeds:
        lines.append(f"- 收录 {len(views)} 篇：高分 {len(high)} / 中分 {len(mid)} / 低分 {len(low)}")
    if note:
        lines.append(f"- **注意**：{note}")
    lines.append("")

    lines.append("## 人工推荐深挖" if seeds else f"## 高分深挖区（score ≥ {deep_threshold}）")
    lines.append("")
    if not high:
        lines.append("（今日无高分篇）")
        lines.append("")
    for v in sorted(high, key=lambda v: -v.stage1.score):
        s1, it = v.stage1, v.item
        lines.append(f"### [{s1.score}] {it.title}")
        authors = ", ".join(it.authors[:6]) + (" 等" if len(it.authors) > 6 else "")
        lines.append(f"**作者**：{authors} · **链接**：{it.url} · "
                     f"**版本**：{it.version or '—'}")
        lines.append("")
        lines.append(f"**速览**：{_val(s1.tldr)}")
        lines.append("")
        lines.append(f"- **问题**：{_val(s1.problem)}")
        lines.append(f"- **方法**：{_val(s1.method)}")
        lines.append(f"- **结论**：{_val(s1.conclusion)}")
        lines.append("")
        if v.dive:
            d = v.dive
            head = "深挖全文" if d.fulltext else "深挖全文（无 HTML 全文，基于摘要）"
            lines.append(f"<details><summary>{head}</summary>")
            lines.append("")
            lines.append(f"- **问题定义**：{_val(d.problem_definition)}")
            lines.append(f"- **方法管线**：{_val(d.method_pipeline)}")
            lines.append(f"- **关键技术**：{_join_list(d.key_techniques)}")
            lines.append(f"- **实验设置**：{_fmt_setup(d.experiment_setup)}")
            lines.append(f"- **代码/工件**：{_join_list(d.code_links)}")
            lines.append(f"- **复现要点（含隐含假设）**：{_val(d.assumptions_and_reproduction)}")
            lines.append(f"- **局限**：{_val(d.limitations)}")
            lines.append(f"- **与相关工作的差异**：{_val(d.related_differences)}")
            lines.append("")
            lines.append("</details>")
        else:
            lines.append("（深挖降级：仅速览）")
        lines.append("")

    if seeds:
        return "\n".join(lines)

    lines.append(f"## 中分速览区（{MID_FLOOR} – {deep_threshold - 1}）")
    lines.append("")
    if not mid:
        lines.append("（今日无中分篇）")
        lines.append("")
    else:
        lines.append("| 分数 | 标题 | 问题 | 方法 | 结论 | 关键细节 |")
        lines.append("|---|---|---|---|---|---|")
        for v in sorted(mid, key=lambda v: -v.stage1.score):
            s1 = v.stage1
            title = f"[{v.item.title}]({v.item.url})"
            lines.append(f"| {s1.score} | {title} | {_cell(_val(s1.problem))} | {_cell(_val(s1.method))} "
                         f"| {_cell(_val(s1.conclusion))} | {_cell(_val(s1.details))} |")
        lines.append("")

    lines.append(f"## 低分区（< {MID_FLOOR}）")
    lines.append("")
    if not low:
        lines.append("（今日无低分篇）")
        lines.append("")
    for v in low:
        if v.stage1:
            lines.append(f"### [{v.stage1.score}] {v.item.title}")
            lines.append(f"**速览**：{_val(v.stage1.tldr)} · **链接**：{v.item.url}")
        else:
            lines.append(f"### [未增强] {v.item.title}")
            lines.append(f"**链接**：{v.item.url}")
        lines.append("")
        lines.append("<details><summary>摘要原文</summary>")
        lines.append("")
        lines.append(v.item.abstract)
        lines.append("")
        lines.append("</details>")
        lines.append("")

    lines.append("## 待沉淀清单")
    lines.append("")
    if not high:
        lines.append("（无高分篇）")
    for v in high:
        lines.append(f"- {v.item.id} — {v.item.title}")
    lines.append("")
    return "\n".join(lines)
