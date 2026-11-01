"""单日编排：fetch → filter → 去重 → stage1 → 高分深挖+PDF → digest → 账本。

降级原则（规格 §7）：digest 永远生成，单点失败不阻塞批次。
"""

import logging
import os
from datetime import date, timedelta
from pathlib import Path

import httpx

from .config import Topics
from .digest import EntryView, render_digest
from .enrich import (DeepSeekClient, Stage1, deep_dive, download_pdf,
                     extract_text, fetch_html, stage1)
from .filter import select_candidates
from .sources.arxiv import ArxivFetchError, fetch_window
from .state import append_records, load_ledger

log = logging.getLogger(__name__)


def _fmt(d: date) -> str:
    return d.strftime("%Y%m%d") + "0000"


def run_day(repo: Path, topics: Topics, as_of: date | None = None) -> Path:
    today = as_of or date.today()
    window_start = today - timedelta(days=topics.window_days - 1)
    ledger_path = repo / "raw" / "arxiv" / "index.jsonl"
    ledger = load_ledger(ledger_path)
    with httpx.Client(timeout=120, headers={"User-Agent": "data-agent-workbench/0.1"}) as http:
        note: str | None = None
        items = []
        try:
            items = fetch_window(http, topics, _fmt(window_start), _fmt(today + timedelta(days=1)))
        except ArxivFetchError as exc:
            log.error("arXiv 抓取失败：%s", exc)
            note = "arXiv 源不可用，滑动窗口将在次日自动补"

        candidates = select_candidates(items, topics.keywords, topics.filter_min_weight)
        fresh = [it for it in candidates if it.id not in ledger]

        s1: dict[str, Stage1] = {}
        if fresh:
            try:
                s1 = stage1(DeepSeekClient(), fresh)
            except Exception:
                log.exception("stage1 整体失败，按未增强降级")
        if fresh and not s1:
            note = note or "LLM 增强失败，以下为纯关键词过滤结果（未增强）"

        views: list[EntryView] = []
        records: list[dict] = []
        for it in fresh:
            rec = s1.get(it.id)
            dive = None
            pdf_rel: str | None = None
            if rec and rec.score >= topics.deep_dive_threshold:
                arxiv_id = it.id.removeprefix("arxiv:")
                pdf_dest = repo / "raw" / "arxiv" / "pdf" / f"{today:%Y-%m}" / f"{arxiv_id}.pdf"
                try:
                    if download_pdf(http, arxiv_id, pdf_dest):
                        pdf_rel = str(pdf_dest.relative_to(repo))
                except Exception:
                    log.warning("PDF 下载失败 %s", it.id)
                html = None
                try:
                    html = fetch_html(http, arxiv_id)
                except Exception:
                    log.warning("HTML 全文抓取失败 %s", it.id)
                try:
                    text = extract_text(html) if html else None
                except Exception:
                    log.warning("全文文本提取失败 %s", it.id)
                    text = None
                try:
                    dive = deep_dive(DeepSeekClient(), it, text)
                except Exception:
                    log.exception("深挖失败 %s，仅保留速览", it.id)
                    dive = None
            views.append(EntryView(item=it, stage1=rec, dive=dive, pdf_path=pdf_rel))
            records.append({
                "id": it.id,
                "date_seen": today.isoformat(),
                "score": rec.score if rec else None,
                "status": "digested",
                "has_pdf": bool(pdf_rel),
                "version": it.version,
            })

        digest_path = repo / "raw" / "daily" / f"{today.isoformat()}.md"
        digest_path.parent.mkdir(parents=True, exist_ok=True)
        if digest_path.exists():
            extra = f"（{len(fresh)} 篇新增未入当日 digest）" if fresh else ""
            log.info("%s：digest 已存在，跳过重写%s", today, extra)
        else:
            # 先写 digest 后记账本：中断时宁可丢 digest 也不留"已 digested 但无 digest 可见"的账本记录（不可变语义下的更优失败模式）
            tmp = digest_path.with_suffix(".md.tmp")
            tmp.write_text(
                render_digest(today.isoformat(), views, topics.deep_dive_threshold, note),
                encoding="utf-8")
            os.replace(tmp, digest_path)
        append_records(ledger_path, records)
        log.info("%s：候选 %d，新增 %d，digest=%s", today, len(candidates), len(fresh), digest_path.name)
        return digest_path
