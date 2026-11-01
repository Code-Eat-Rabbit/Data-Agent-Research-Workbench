import subprocess
from datetime import date
from pathlib import Path

import pipeline.seeds as seeds
from pipeline.config import Keyword, Topics
from pipeline.enrich import DeepDive, Stage1
from pipeline.sources.base import Item

TOPICS = Topics(categories=["cs.DB"], keywords=[Keyword("text to sql", 5)],
                filter_min_weight=4, deep_dive_threshold=8, window_days=3)
TODAY = date(2026, 11, 1)


def _seed_item(n, title="seed paper"):
    return Item(id=f"arxiv:2305.0000{n}", source="arxiv", type="paper", title=title,
                authors=["Alice"], url=f"https://arxiv.org/abs/2305.0000{n}",
                published_date="2023-05-01", abstract="text to sql agent", version="v2")


def _write_inbox(tmp_repo, content):
    inbox = tmp_repo / "raw" / "inbox.txt"
    inbox.parent.mkdir(parents=True, exist_ok=True)
    inbox.write_text(content, encoding="utf-8")
    return inbox


class _FakeProc:
    def __init__(self, returncode=0):
        self.returncode = returncode


def test_fulltext_via_docling_reads_markdown(tmp_path, monkeypatch):
    pdf = tmp_path / "2305.03111.pdf"
    pdf.write_bytes(b"%PDF-fake")

    def fake_which(name):
        return "/opt/homebrew/bin/docling" if name == "docling" else None

    def fake_run(cmd, **kw):
        outdir = Path(cmd[cmd.index("-o") + 1])
        outdir.mkdir(parents=True, exist_ok=True)
        (outdir / "2305.03111.md").write_text("# 转出的全文", encoding="utf-8")
        return _FakeProc(0)

    monkeypatch.setattr(seeds.shutil, "which", fake_which)
    monkeypatch.setattr(seeds.subprocess, "run", fake_run)
    assert seeds._fulltext_via_docling(pdf) == "# 转出的全文"


def test_fulltext_via_docling_absent_cli_returns_none(tmp_path, monkeypatch):
    monkeypatch.setattr(seeds.shutil, "which", lambda name: None)
    assert seeds._fulltext_via_docling(tmp_path / "x.pdf") is None


def test_fulltext_via_docling_nonzero_exit_returns_none(tmp_path, monkeypatch):
    pdf = tmp_path / "2305.03111.pdf"
    pdf.write_bytes(b"%PDF-fake")
    monkeypatch.setattr(seeds.shutil, "which", lambda name: "/opt/homebrew/bin/docling")
    monkeypatch.setattr(seeds.subprocess, "run", lambda cmd, **kw: _FakeProc(1))
    assert seeds._fulltext_via_docling(pdf) is None


def test_fulltext_via_docling_timeout_returns_none(tmp_path, monkeypatch):
    pdf = tmp_path / "2305.03111.pdf"
    pdf.write_bytes(b"%PDF-fake")
    monkeypatch.setattr(seeds.shutil, "which", lambda name: "/opt/homebrew/bin/docling")

    def boom(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, 300)

    monkeypatch.setattr(seeds.subprocess, "run", boom)
    assert seeds._fulltext_via_docling(pdf) is None
