import json
from datetime import date

import pipeline.runner as runner
from pipeline.config import Keyword, Topics
from pipeline.enrich import DeepDive, Stage1
from pipeline.sources.base import Item
from pipeline.state import load_ledger

TOPICS = Topics(categories=["cs.DB"], keywords=[Keyword("text to sql", 5)],
                filter_min_weight=4, deep_dive_threshold=8, window_days=3)


def _item(i, title):
    return Item(id=f"arxiv:2610.0000{i}", source="arxiv", type="paper", title=title,
                authors=[], url=f"u{i}", published_date="2026-10-30",
                abstract="text to sql agent", version="v1")


ITEMS = [_item(1, "high"), _item(2, "mid"), _item(3, "low")]
SCORES = {"arxiv:2610.00001": 9, "arxiv:2610.00002": 7, "arxiv:2610.00003": 3}


def _patch(monkeypatch, scores=SCORES, dive_ok=True):
    monkeypatch.setattr(runner, "fetch_window", lambda *a, **k: ITEMS)
    calls = {"stage1": 0, "deep": 0}

    def fake_stage1(llm, fresh, chunk=20):
        calls["stage1"] += 1
        return {iid: Stage1(score=s, tldr="t") for iid, s in scores.items()
                if iid in {f.id for f in fresh}}

    def fake_deep(llm, it, text):
        calls["deep"] += 1
        return DeepDive(problem_definition="pd", fulltext=text is not None)

    def fake_pdf(http, aid, dest):
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"%PDF")
        return True

    monkeypatch.setattr(runner, "stage1", fake_stage1)
    monkeypatch.setattr(runner, "deep_dive", fake_deep)
    monkeypatch.setattr(runner, "download_pdf", fake_pdf)
    monkeypatch.setattr(runner, "fetch_html", lambda http, aid: "<p>full</p>")
    if not dive_ok:
        monkeypatch.setattr(runner, "deep_dive",
                            lambda llm, it, text: (_ for _ in ()).throw(ValueError("boom")))
    return calls


def test_run_day_end_to_end(tmp_repo, monkeypatch):
    calls = _patch(monkeypatch)
    out = runner.run_day(tmp_repo, TOPICS, as_of=date(2026, 10, 31))

    assert out == tmp_repo / "raw/daily/2026-10-31.md"
    md = out.read_text(encoding="utf-8")
    assert "### [9] high" in md and "| 7 | [mid](u2)" in md
    assert "## 待沉淀清单" in md
    ledger = load_ledger(tmp_repo / "raw/arxiv/index.jsonl")
    assert len(ledger) == 3
    assert ledger["arxiv:2610.00001"] == {
        "id": "arxiv:2610.00001", "date_seen": "2026-10-31", "score": 9,
        "status": "digested", "has_pdf": True, "version": "v1"}
    assert ledger["arxiv:2610.00002"]["has_pdf"] is False
    assert (tmp_repo / "raw/arxiv/pdf/2026-10/2610.00001.pdf").exists()
    assert calls["deep"] == 1  # 只有高分进第二段


def test_run_day_idempotent_rerun(tmp_repo, monkeypatch):
    calls = _patch(monkeypatch)
    runner.run_day(tmp_repo, TOPICS, as_of=date(2026, 10, 31))
    runner.run_day(tmp_repo, TOPICS, as_of=date(2026, 10, 31))
    assert calls["stage1"] == 1  # 重跑不重复调 LLM
    assert len(load_ledger(tmp_repo / "raw/arxiv/index.jsonl")) == 3


def test_run_day_arxiv_failure_still_writes_digest(tmp_repo, monkeypatch):
    def boom(*a, **k):
        raise runner.ArxivFetchError("down")
    monkeypatch.setattr(runner, "fetch_window", boom)
    out = runner.run_day(tmp_repo, TOPICS, as_of=date(2026, 10, 31))
    md = out.read_text(encoding="utf-8")
    assert "arXiv 源不可用" in md
    assert not (tmp_repo / "raw/arxiv/index.jsonl").exists()


def test_run_day_stage1_failure_degrades(tmp_repo, monkeypatch):
    monkeypatch.setattr(runner, "fetch_window", lambda *a, **k: ITEMS)

    def fail(llm, fresh, chunk=20):
        raise RuntimeError("llm down")
    monkeypatch.setattr(runner, "stage1", fail)
    out = runner.run_day(tmp_repo, TOPICS, as_of=date(2026, 10, 31))
    md = out.read_text(encoding="utf-8")
    assert "未增强" in md and "[未增强] high" in md
    ledger = load_ledger(tmp_repo / "raw/arxiv/index.jsonl")
    assert ledger["arxiv:2610.00001"]["score"] is None


def test_run_day_deep_dive_failure_keeps_tldr(tmp_repo, monkeypatch):
    _patch(monkeypatch, dive_ok=False)
    out = runner.run_day(tmp_repo, TOPICS, as_of=date(2026, 10, 31))
    md = out.read_text(encoding="utf-8")
    assert "（深挖降级：仅速览）" in md
    ledger = load_ledger(tmp_repo / "raw/arxiv/index.jsonl")
    assert ledger["arxiv:2610.00001"]["score"] == 9
    assert ledger["arxiv:2610.00001"]["has_pdf"] is True


def test_run_day_does_not_clobber_existing_digest(tmp_repo, monkeypatch):
    _patch(monkeypatch)
    sentinel = tmp_repo / "raw/daily/2026-10-31.md"
    sentinel.write_text("# 既有 digest 不得被覆盖\n", encoding="utf-8")
    runner.run_day(tmp_repo, TOPICS, as_of=date(2026, 10, 31))
    assert "既有 digest 不得被覆盖" in sentinel.read_text(encoding="utf-8")
    assert len(load_ledger(tmp_repo / "raw/arxiv/index.jsonl")) == 3
