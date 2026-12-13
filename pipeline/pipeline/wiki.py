"""论文卡声明主题归属。保留已有的主题评语，补齐反向引用。"""

import json
import re
from datetime import date

import yaml

from .digest import _cell
from .state import load_ledger


def _pages(folder, kind, sections):
    pages = {}
    for path in sorted(folder.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        front = text.split("---\n", 2)
        if len(front) != 3 or front[0]:
            raise ValueError(f"{path} 缺少 YAML 头部")
        data = yaml.safe_load(front[1])
        if data.get("type") != kind or not isinstance(data.get("title"), str) or not data["title"].strip():
            raise ValueError(f"{path} 类型或标题无效")
        for heading in sections:
            if not re.search(rf"^## {heading}(?:（.*）)?$", front[2], re.M):
                raise ValueError(f"{path} 缺少章节 {heading}")
        pages[path.stem] = data
    return pages


def load_wiki(repo):
    wiki = repo / "wiki"
    papers = _pages(wiki / "papers", "paper", ["TL;DR", "问题", "方法管线", "实验", "局限", "链接"])
    concepts = _pages(wiki / "concepts", "concept", ["定义", "当前认识", "关键论文", "开放问题"])
    return papers, concepts


def sync_wiki(repo, *, check=False):
    wiki = repo / "wiki"
    papers, concepts = load_wiki(repo)
    path = repo / "raw/arxiv/index.jsonl"
    ledger = load_ledger(path)
    if len(ledger) != len(path.read_text().splitlines()):
        raise ValueError("账本存在坏行或重复 ID")
    links = {slug: [] for slug in concepts}
    index = ["# 研究知识库", "", "## Papers", "",
             "| arXiv | 论文 | 评分 | 收录日期 | 主题 |", "|---|---|---|---|---|"]
    for key, card in papers.items():
        record = ledger.get(f"arxiv:{key}")
        if not record or card.get("arxiv_id") != key or card.get("source") != "arxiv":
            raise ValueError(f"{key} 与账本或文件名不一致")
        url = f"https://arxiv.org/abs/{key}"
        if card.get("url") != url or card["score"] != record["score"]:
            raise ValueError(f"{key} 链接或评分与账本不符")
        day = date.fromisoformat(str(card["date_ingested"]))
        origin = "seeds" if record.get("origin") == "seed" else "daily"
        source = f"raw/{origin}/{record['date_seen']}.md"
        if card.get("sources") != [source] or url not in (repo / source).read_text():
            raise ValueError(f"{key} 来源应为 {source}")
        tags = card.get("concepts")
        if not isinstance(tags, list) or not tags or len(set(tags)) != len(tags):
            raise ValueError(f"{key} 主题为空或重复")
        refs = []
        for tag in tags:
            match = re.fullmatch(r"\[\[([a-z0-9-]+)\]\]", tag)
            if not match or match[1] not in concepts:
                raise ValueError(f"{key} 未知主题 {tag}")
            slug = match[1]
            links[slug].append(key)
            refs.append(f"[{slug}](concepts/{slug}.md)")
        index.append(f"| [{key}]({url}) | [{_cell(card['title'])}](papers/{key}.md) | "
                     f"{card['score']} | {day} | {', '.join(refs)} |")

    index += ["", "## Concepts", "", "| 主题 | 创建日期 | 论文数 |", "|---|---|---|"]
    for slug, data in concepts.items():
        page = wiki / "concepts" / f"{slug}.md"
        text = page.read_text()
        before, section = text.split("## 关键论文\n", 1)
        body, after = section.split("## 开放问题\n", 1)
        existing = {}
        for line in body.splitlines():
            if not line.strip():
                continue
            match = re.match(r"^- \[\[(\d{4}\.\d{4,5})\]\]", line)
            if not match or match[1] in existing:
                raise ValueError(f"{page} 关键论文格式错误或重复：{line}")
            existing[match[1]] = line
        keys = links[slug]
        if set(existing) - set(keys):
            raise ValueError(f"{page} 存在无对应论文卡的评语，请确认并移除")
        additions = [f"- [[{k}]] — {papers[k]['title']}" for k in keys if k not in existing]
        if additions and not check:
            page.write_text(before + "## 关键论文\n" + body.rstrip() + "\n" +
                            "\n".join(additions) + "\n\n## 开放问题\n" + after)
        created = date.fromisoformat(str(data["created"]))
        index.append(f"| [{_cell(data['title'])}](concepts/{slug}.md) | {created} | {len(keys)} |")

    if not check:
        (wiki / "index.md").write_text("\n".join(index) + "\n")
        for key, record in ledger.items():
            record["status"] = "ingested" if key.removeprefix("arxiv:") in papers else "digested"
        tmp = path.with_suffix(".tmp")
        tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in ledger.values()))
        tmp.replace(path)
