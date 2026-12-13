"""从已有日报和推荐批次生成首页与月度索引，无需模型或网络。"""

import re
from collections import defaultdict
from datetime import date, timedelta
from html import escape

from .digest import _cell
from .state import load_ledger
from .wiki import load_wiki

START = "<!-- papers:start -->"
END = "<!-- papers:end -->"


def _entries(text):
    for section in re.split(r"(?m)(?=^#{1,3} )", text):
        heading = re.match(r"^### \[(?:\d+|未增强)\] (.+)\n", section)
        if heading:
            body = section[heading.end():].rstrip().removesuffix("\n---").rstrip()
            intro = "\n".join(body.splitlines()[:3])
            link = re.search(r"\*\*链接\*\*：https://arxiv.org/abs/(\d{4}\.\d{4,5})", intro)
            summary = re.search(r"\*\*速览\*\*：(.+)", intro)
            if link:
                tldr = summary[1].split(" · **链接**")[0] if summary else ""
                yield link[1], heading[1], tldr, body
            continue
        for line in section.splitlines():
            row = re.fullmatch(r"\| \d+ \| \[(.+)\]\(https://arxiv.org/abs/(\d{4}\.\d{4,5})\) \| (.*) \|", line)
            if row:
                cells = row[3].split(" | ")
                labels = ("问题", "方法", "结论", "关键细节") if len(cells) == 4 else ("速览",)
                body = "\n".join(
                    f"- **{label}**：{value.replace(r'\|', '|')}" for label, value in zip(labels, cells))
                yield row[2], row[1], cells[2] if len(cells) >= 3 else cells[0], body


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
    for score, key, title, summary, seed, wiki_label, wiki_path in sorted(rows, key=lambda r: -(r[0] or 0)):
        paper = (f"{_clean(title)} · [arXiv](https://arxiv.org/abs/{key}) · "
                 f"[{wiki_label}]({prefix}{wiki_path})")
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
    papers, concepts = load_wiki(repo)
    sources, days = defaultdict(dict), defaultdict(list)
    seen = set()
    overviews = {}
    for folder in ("daily", "seeds"):
        for path in sorted((repo / "raw" / folder).glob("*.md")):
            day = date.fromisoformat(path.stem)
            text = path.read_text(encoding="utf-8")
            label = "日报" if folder == "daily" else "人工推荐"
            if "arXiv 源不可用" in text:
                label = "抓取失败"
            sources[day][label] = path.relative_to(repo).as_posix()
            for key, title, summary, body in _entries(text):
                uid = f"arxiv:{key}"
                if uid in seen or uid not in ledger or ledger[uid]["date_seen"] != path.stem:
                    raise ValueError(f"{path} 论文重复或与账本不一致：{key}")
                seen.add(uid)
                score = ledger[uid]["score"]
                if key in papers:
                    wiki_label, wiki_path = "Wiki 分析", f"wiki/papers/{key}.md"
                else:
                    wiki_label = "Wiki 摘要" if score is None else "Wiki 速览"
                    wiki_path = f"wiki/papers/digests/{key}.md"
                    status = "未评分 · 原始摘要" if score is None else f"{score}/10 · 存档分析"
                    overviews[wiki_path] = (
                        f"# {_clean(title)}\n\n{day} · {status}\n\n"
                        f"[arXiv 原文](https://arxiv.org/abs/{key}) · "
                        f"[来源存档](../../../{sources[day][label]})\n\n{body}\n"
                    )
                days[day].append((score, key, title, summary, folder == "seeds", wiki_label, wiki_path))
    if ledger.keys() - seen:
        raise ValueError(f"缺少对应日报条目：{ledger.keys() - seen}")
    latest = max(sources)
    recent = sum(len(rows) for d, rows in days.items() if latest - d < timedelta(days=7))
    high = sum((r["score"] or 0) >= threshold for r in ledger.values())
    status = "抓取失败" if "抓取失败" in sources[latest] else f"新增 {len(days[latest])} 篇"
    home = [f"**最近记录 · {latest}**　{status}", "",
            "| 累计收录 | 近 7 天新增 | 精选 ≥ " + str(threshold) + " 分 | Wiki 知识卡 |",
            "|---:|---:|---:|---:|", f"| {len(seen)} | {recent} | {high} | {len(papers)} |", "",
            "## 研究知识库", "", "[完整论文与主题索引](wiki/index.md)", ""]
    if concepts:
        home += ["**研究主题**", "", " · ".join(
            f"[{_clean(data['title'])}](wiki/concepts/{slug}.md)" for slug, data in concepts.items()), ""]
    if papers:
        latest_cards = sorted(papers, key=lambda key: (str(papers[key]["date_ingested"]), key), reverse=True)[:5]
        home += ["**最近整理的论文**", "", *(
            f"- [{_clean(papers[key]['title'])}](wiki/papers/{key}.md)" for key in latest_cards), ""]
    home += ["## 每日论文更新", ""]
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
    if overviews:
        (repo / "wiki/papers/digests").mkdir(parents=True, exist_ok=True)
        for wiki_path, overview in overviews.items():
            (repo / wiki_path).write_text(overview, encoding="utf-8")
    (repo / "archive").mkdir(exist_ok=True)
    for month, lines in months.items():
        (repo / f"archive/{month}.md").write_text(
            f"# {month} 论文归档\n\n[返回首页](../README.md)\n\n" + "\n".join(lines))
    path.write_text(original.split(START)[0] + START + "\n\n" + "\n".join(home)
                    + "\n" + END + original.split(END)[1])
