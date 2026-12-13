import json
from pathlib import Path
from shutil import copytree

import pytest

from pipeline.readme import build_readme
from pipeline.wiki import sync_wiki


@pytest.fixture
def research(tmp_path):
    root = Path(__file__).resolve().parents[2]
    for folder in ("raw/daily", "raw/seeds", "wiki"):
        copytree(root / folder, tmp_path / folder)
    path = tmp_path / "raw/arxiv/index.jsonl"
    path.parent.mkdir()
    path.write_bytes((root / "raw/arxiv/index.jsonl").read_bytes())
    (tmp_path / "README.md").write_text("intro\n<!-- papers:start -->\n<!-- papers:end -->\nend")
    return tmp_path


def test_rebuild_history(research):
    build_readme(research, 8)
    home = (research / "README.md").read_text()
    assert home.startswith("intro") and home.endswith("end")
    assert home.count("### ") == 7
    assert "抓取失败" in (research / "archive/2026-12.md").read_text()
    assert "人工推荐" in (research / "archive/2026-11.md").read_text()
    assert "2610.38294" in (research / "archive/2026-10.md").read_text()
    build_readme(research, 8)
    assert home == (research / "README.md").read_text()


def test_readme_wiki_index_and_paper_links(research):
    concept = research / "wiki/concepts/text-to-sql.md"
    concept.write_text(concept.read_text().replace("title: text-to-SQL", "title: SQL 生成"))
    build_readme(research, 8)

    home = (research / "README.md").read_text()
    overview, daily = home.split("## 每日论文更新", 1)
    assert "[SQL 生成](wiki/concepts/text-to-sql.md)" in overview
    assert "(wiki/papers/2612.10222.md)" in overview
    assert "[arXiv](https://arxiv.org/abs/2612.10222) · [Wiki 分析](wiki/papers/2612.10222.md)" in daily
    assert "[Wiki 速览](wiki/papers/digests/2612.11688.md)" in daily

    archive = (research / "archive/2026-12.md").read_text()
    assert "[Wiki 摘要](../wiki/papers/digests/2612.14040.md)" in archive
    pages = research / "wiki/papers/digests"
    assert "**结论**：GEX" in (pages / "2612.11688.md").read_text()
    assert "未评分 · 原始摘要" in (pages / "2612.14040.md").read_text()
    assert "Isabelle/HOL" in (pages / "2612.14040.md").read_text()


def test_wiki_links_and_status(research):
    concept = research / "wiki/concepts/text-to-sql.md"
    text = concept.read_text()
    concept.write_text("\n".join(line for line in text.splitlines()
                                 if not line.startswith("- [[2612.10222]]")) + "\n")
    ledger = research / "raw/arxiv/index.jsonl"
    ledger.write_text(ledger.read_text().replace('"ingested"', '"digested"'))
    sync_wiki(research)
    assert "- [[2612.10222]]" in concept.read_text()
    assert "papers/2612.10222.md" in (research / "wiki/index.md").read_text()
    assert any(r["id"] == "arxiv:2612.10222" and r["status"] == "ingested"
               for r in map(json.loads, ledger.read_text().splitlines()))
    page = research / "wiki/papers/2612.10222.md"
    page.write_text(page.read_text().replace("[[text-to-sql]]", "[[missing]]"))
    with pytest.raises(ValueError, match="未知主题"):
        sync_wiki(research, check=True)


def test_broken_markers_preserve_readme(research):
    path = research / "README.md"
    path.write_text("manual intro")
    with pytest.raises(ValueError, match="标记"):
        build_readme(research, 8)
    assert path.read_text() == "manual intro"
