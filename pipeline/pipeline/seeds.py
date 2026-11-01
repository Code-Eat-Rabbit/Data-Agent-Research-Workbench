"""种子收件箱：raw/inbox.txt → 按 id 抓取 → 完整深挖 → raw/seeds/ 存档 → 账本。

规格：docs/superpowers/specs/2026-11-01-seed-literature-inbox-design.md
- run/backfill 开头消费；成功行移出收件箱，失败行保留重试
- stage1 仅取速览/三要素，分数弃用（钦定 SEED_SCORE）
- 全文降级链：arxiv HTML → 本地 PDF + docling CLI → 仅摘要
"""

import logging
import os
import shutil
import subprocess
import tempfile
from datetime import date, datetime
from pathlib import Path

import httpx

from .config import Topics
from .digest import EntryView, render_digest
from .enrich import (DeepSeekClient, Stage1, deep_dive, download_pdf,
                     extract_text, fetch_html, stage1)
from .inbox import parse_inbox, read_inbox, write_inbox
from .sources.arxiv import fetch_by_id
from .state import append_records, load_ledger

log = logging.getLogger(__name__)

SEED_SCORE = 9
DOCLING_TIMEOUT = 300


def _fulltext_via_docling(pdf_path: Path) -> str | None:
    """本机 docling CLI 转 PDF → markdown 文本；任何失败返回 None（降级摘要）。"""
    exe = shutil.which("docling")
    if not exe:
        return None
    with tempfile.TemporaryDirectory() as td:
        try:
            proc = subprocess.run(
                [exe, "convert", str(pdf_path), "--to", "md", "--output", td],
                capture_output=True, timeout=DOCLING_TIMEOUT)
        except (subprocess.TimeoutExpired, OSError):
            log.warning("docling 转换失败 %s", pdf_path.name, exc_info=True)
            return None
        if proc.returncode != 0:
            log.warning("docling 非零退出 %s：rc=%s", pdf_path.name, proc.returncode)
            return None
        mds = sorted(Path(td).glob("*.md"))
        if not mds:
            log.warning("docling 未产出 markdown：%s", pdf_path.name)
            return None
        return mds[0].read_text(encoding="utf-8")[:120_000]


def _render_seed_batch(views, notes, today: date, threshold: int, first: bool) -> str:
    body = render_digest(today.isoformat(), views, threshold,
                         note="；".join(notes) or None,
                         title=f"# 种子库 · {today.isoformat()}" if first else "")
    return body if first else body + "\n"


def process_inbox(repo: Path, topics: Topics, today: date | None = None) -> Path | None:
    """消费收件箱（规格 §4.4）。空收件箱/API 整批失败 → 返回 None 且不写任何文件。"""
    today = today or date.today()
    inbox_path = repo / "raw" / "inbox.txt"
    text = read_inbox(inbox_path)
    if not text:
        return None
    ids, keep_lines = parse_inbox(text)
    garbage = [ln for ln in keep_lines if not ln.startswith("#")]
    if garbage:
        log.warning("收件箱存在无法解析的行（保留原处）：%s", garbage)
    if not ids:
        return None

    ledger_path = repo / "raw" / "arxiv" / "index.jsonl"
    ledger = load_ledger(ledger_path)
    skipped = [i for i in ids if f"arxiv:{i}" in ledger]
    todo = [i for i in ids if f"arxiv:{i}" not in ledger]

    views: list[EntryView] = []
    records: list[dict] = []
    failed: list[str] = []
    notes: list[str] = []
    if skipped:
        notes.append("已在账本，跳过：" + "、".join(skipped))
    if garbage:
        notes.append("收件箱无法解析的行已保留：" + "、".join(garbage))

    if todo:
        with httpx.Client(timeout=120,
                          headers={"User-Agent": "data-agent-workbench/0.1"}) as http:
            try:
                items = fetch_by_id(http, todo)
            except Exception:
                log.exception("种子元数据抓取失败，整批保留收件箱待重试")
                return None  # 收件箱未动，下次运行重试
            found = {it.id.removeprefix("arxiv:"): it for it in items}
            missing = [i for i in todo if i not in found]
            if missing:
                notes.append("API 未返回（保留重试）：" + "、".join(missing))
                failed.extend(missing)
            s1: dict[str, Stage1] = stage1(DeepSeekClient(), list(found.values()))
            abstract_only: list[str] = []
            for arxiv_id, it in found.items():
                pdf_rel: str | None = None
                try:
                    pdf_dest = (repo / "raw" / "arxiv" / "pdf" /
                                f"{today:%Y-%m}" / f"{arxiv_id}.pdf")
                    has_pdf = download_pdf(http, arxiv_id, pdf_dest)
                    if has_pdf:
                        pdf_rel = str(pdf_dest.relative_to(repo))
                    fulltext: str | None = None
                    try:
                        html = fetch_html(http, arxiv_id)
                    except Exception:
                        log.warning("种子 HTML 抓取失败 %s", it.id)
                        html = None
                    if html:
                        fulltext = extract_text(html)
                    elif has_pdf:
                        fulltext = _fulltext_via_docling(pdf_dest)
                    if not fulltext:
                        abstract_only.append(arxiv_id)
                    dive = deep_dive(DeepSeekClient(), it, fulltext)
                except Exception:
                    log.exception("种子处理失败 %s，保留收件箱重试", it.id)
                    failed.append(arxiv_id)
                    continue
                rec1 = s1.get(it.id) or Stage1(score=SEED_SCORE)
                seed_s1 = Stage1(score=SEED_SCORE, tldr=rec1.tldr, problem=rec1.problem,
                                 method=rec1.method, conclusion=rec1.conclusion,
                                 details=rec1.details)
                views.append(EntryView(item=it, stage1=seed_s1, dive=dive, pdf_path=pdf_rel))
                records.append({
                    "id": it.id, "date_seen": today.isoformat(), "score": SEED_SCORE,
                    "status": "digested", "has_pdf": bool(pdf_rel),
                    "version": it.version, "origin": "seed",
                })
            if abstract_only:
                notes.append("全文不可达（仅摘要深挖）：" + "、".join(abstract_only))

    seeds_path = repo / "raw" / "seeds" / f"{today.isoformat()}.md"
    if views or notes:
        first = not seeds_path.exists()
        body = _render_seed_batch(views, notes, today, topics.deep_dive_threshold, first)
        if first:
            merged = body
        else:
            stamp = datetime.now().strftime("%H:%M")
            merged = (seeds_path.read_text(encoding="utf-8").rstrip("\n") +
                      f"\n\n---\n\n## 追加批次 {stamp}（{len(views)} 篇）\n\n" + body)
        seeds_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = seeds_path.with_suffix(".md.tmp")
        tmp.write_text(merged, encoding="utf-8")
        os.replace(tmp, seeds_path)

    if records:
        append_records(ledger_path, records)
    write_inbox(inbox_path, keep_lines, failed)
    log.info("种子批次：%d 入库，%d 跳过，%d 失败保留", len(records), len(skipped), len(failed))
    return seeds_path
