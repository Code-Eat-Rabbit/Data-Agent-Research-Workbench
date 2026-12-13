"""采集、评分及归档。日报与人工推荐共用同一套分析流程。"""

import logging
from datetime import date, timedelta
from pathlib import Path

import httpx

from .config import Topics
from .digest import EntryView, render_digest
from .enrich import DeepSeekClient, deep_dive, extract_text, fetch_html, stage1
from .filter import select_candidates
from .sources.arxiv import fetch_window
from .state import append_records, load_ledger

log = logging.getLogger(__name__)


def _fmt(d: date) -> str:
    return d.strftime("%Y%m%d") + "0000"


def run_day(repo: Path, topics: Topics, as_of: date | None = None) -> Path:
    today = as_of or date.today()
    start = today - timedelta(days=topics.window_days - 1)
    with httpx.Client(timeout=180, headers={"User-Agent": "data-agent-workbench/0.1"}) as http:
        items = fetch_window(http, topics, _fmt(start), _fmt(today + timedelta(days=1)))
        candidates = select_candidates(items, topics.keywords, topics.filter_min_weight)
        return archive(repo, topics, today, http, candidates)


def archive(repo, topics, today, http, items, *, seeds=False):
    ledger_path = repo / "raw/arxiv/index.jsonl"
    ledger = load_ledger(ledger_path)
    fresh = {it.id: it for it in items if it.id not in ledger}
    path = repo / "raw" / ("seeds" if seeds else "daily") / f"{today}.md"
    if not fresh and (seeds or path.exists()):
        return path

    views, records = [], []
    llm = DeepSeekClient(http)
    scores = stage1(llm, list(fresh.values())) if fresh else {}
    if fresh and not fresh.keys() & scores.keys():
        raise RuntimeError("评分失败，未写入账本，请重试")
    for key, item in fresh.items():
        score = scores.get(key)
        if not score:
            log.warning("评分失败，跳过并保留待重试 %s", key)
            continue
        dive = None
        if seeds or score.score >= topics.deep_dive_threshold:
            text = None
            try:
                html = fetch_html(http, key.removeprefix("arxiv:"))
                text = extract_text(html) if html else None
            except Exception:
                log.warning("无法读取 HTML，使用摘要 %s", key)
            try:
                dive = deep_dive(llm, item, text)
            except Exception:
                log.exception("深挖失败 %s", key)
            if seeds and not dive:
                log.warning("补录深挖失败，稍后重试 %s", key)
                continue
        views.append(EntryView(item, score, dive))
        record = {"id": key, "date_seen": today.isoformat(), "score": score.score,
                  "status": "digested", "version": item.version}
        if seeds:
            record["origin"] = "seed"
        records.append(record)

    if seeds and not views:
        raise RuntimeError("补录失败，未写入账本")
    title = f"# 种子库 · {today}" if seeds else None
    prefix = ""
    if path.exists():
        prefix = path.read_text(encoding="utf-8").rstrip() + "\n\n---\n\n"
        title = f"## 追加批次（{len(views)} 篇）"
    body = render_digest(today.isoformat(), views, topics.deep_dive_threshold, title=title, seeds=seeds)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".md.tmp")
    tmp.write_text(prefix + body, encoding="utf-8")
    tmp.replace(path)
    append_records(ledger_path, records)
    log.info("%s 新增 %d 篇", path.name, len(records))
    return path
