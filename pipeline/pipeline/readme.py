"""从已有日报和推荐批次生成首页与月度索引，无需模型或网络。"""

import re
from collections import defaultdict
from datetime import date, timedelta
from html import escape

from .digest import _cell
from .state import load_ledger

START = "<!-- papers:start -->"
END = "<!-- papers:end -->"


def _entries(text):
    lines = text.splitlines()
    for i, line in enumerate(lines):
        row = re.match(r"^\| \d+ \| \[(.+)\]\(https://arxiv.org/abs/([\d.]+)\) \| (.*)", line)
        if row:
            cells = row[3].split(" | ")
            yield row[2], row[1], cells[2] if len(cells) >= 3 else cells[0]
        heading = re.match(r"^### \[(?:\d+|未增强)\] (.+)", line)
        if heading:
            block = "\n".join(lines[i+1:i+4])
            link = re.search(r"https://arxiv.org/abs/([0-9]{4}\.[0-9]{4,5})", block)
            summary = re.search(r"\*\*速览\*\*：(.+)", block)
            if link:
                yield link[1], heading[1], summary[1].split(" · **链接**")[0] if summary else ""


def _clean(value):
    return _cell(escape(value.replace(r"\|", "|"), quote=False)).replace("[", "&#91;").replace("]", "&#93;")


def render_day(day, rows, sources, threshold, prefix=""):
    high = sum((r[0] or 0) >= threshold for r in rows)
    links = " · ".join(f"[{name}]({prefix}{path})" for name, path in sources.items())
    status = f"新增 {len(rows)} 篇 · 精选 {high} 篇"
    if "抓取失败" in sources and not rows:
        status = "抓取失败"
    lines = [f"### {day} · {status}", "", links, ""]
    mid, low = [], []
    for score, key, title, summary, seed in sorted(rows, key=lambda r: -(r[0] or 0)):
        paper = f"[{_clean(title)}](https://arxiv.org/abs/{key})"
        if seed:
            paper = "人工推荐 · " + paper
        summary = _clean(summary) if summary else ""
        if (score or 0) >= threshold:
            lines += [f"**★ {score}/10** · {paper}", "", summary or "详见当日分析", ""]
        elif score is not None and score >= 6:
            mid.append(f"| {score} | {paper} | {summary} |")
        else:
            label = "未评分" if score is None else f"{score}/10"
            low.append(f"- {label} · {paper}" + (f" — {summary}" if summary else ""))
    if mid:
        lines += ["| 评分 | 论文 | 研究结论 |", "|---|---|---|", *mid, ""]
    if low:
        lines += [f"<details><summary>其他论文与未评分条目（{len(low)} 篇）</summary>",
                  "", *low, "", "</details>", ""]
    return lines


def build_readme(repo, threshold):
    ledger = load_ledger(repo / "raw/arxiv/index.jsonl")
    sources, days = defaultdict(dict), defaultdict(list)
    seen = set()
    for folder in ("daily", "seeds"):
        for path in sorted((repo / "raw" / folder).glob("*.md")):
            day = date.fromisoformat(path.stem)
            text = path.read_text(encoding="utf-8")
            label = "日报" if folder == "daily" else "人工推荐"
            if "arXiv 源不可用" in text:
                label = "抓取失败"
            sources[day][label] = path.relative_to(repo).as_posix()
            for key, title, summary in _entries(text):
                uid = f"arxiv:{key}"
                if uid in seen or uid not in ledger or ledger[uid]["date_seen"] != path.stem:
                    raise ValueError(f"{path} 论文重复或与账本不一致：{key}")
                seen.add(uid)
                days[day].append((ledger[uid]["score"], key, title, summary, folder == "seeds"))
    if ledger.keys() - seen:
        raise ValueError(f"缺少对应日报条目：{ledger.keys() - seen}")
    latest = max(sources)
    recent = sum(len(rows) for d, rows in days.items() if latest - d < timedelta(days=7))
    high = sum((r["score"] or 0) >= threshold for r in ledger.values())
    cards = len(list((repo / "wiki/papers").glob("*.md")))
    status = "抓取失败" if "抓取失败" in sources[latest] else f"新增 {len(days[latest])} 篇"
    home = [f"**最近记录 · {latest}**　{status}", "",
            "| 累计收录 | 近 7 天新增 | 精选 ≥ " + str(threshold) + " 分 | Wiki 知识卡 |",
            "|---:|---:|---:|---:|", f"| {len(seen)} | {recent} | {high} | {cards} |", "",
            "## 每日论文更新", ""]
    months = defaultdict(list)
    count = 0
    for day in sorted(sources, reverse=True):
        rows = days[day]
        if rows and count < 7:
            home += render_day(day, rows, sources[day], threshold)
            count += 1
        months[day.strftime("%Y-%m")] += render_day(day, rows, sources[day], threshold, "../")
    home += ["## 历史归档", "", " · ".join(f"[{m}](archive/{m}.md)" for m in months), ""]
    path = repo / "README.md"
    original = path.read_text(encoding="utf-8")
    if original.count(START) != 1 or original.count(END) != 1 or original.index(END) < original.index(START):
        raise ValueError("README 自动更新标记缺失或顺序错误")
    (repo / "archive").mkdir(exist_ok=True)
    for month, lines in months.items():
        (repo / f"archive/{month}.md").write_text(
            f"# {month} 论文归档\n\n[返回首页](../README.md)\n\n" + "\n".join(lines))
    path.write_text(original.split(START)[0] + START + "\n\n" + "\n".join(home)
                    + "\n" + END + original.split(END)[1])
