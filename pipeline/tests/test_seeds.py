import json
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
        outdir = Path(cmd[cmd.index("--output") + 1])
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


def _patch_pipeline(monkeypatch, items, text_full="<p>full</p>", dive_ok=True,
                    fetch_error=None):
    """mock seeds 模块命名空间内的全部外部依赖；返回调用记录。"""
    calls = {"dive_texts": [], "pdf": []}

    def fake_fetch_by_id(http, ids):
        if fetch_error:
            raise fetch_error
        return [it for it in items if it.id.removeprefix("arxiv:") in ids]

    def fake_stage1(llm, fresh, chunk=20):
        return {it.id: Stage1(score=5, tldr="速览", problem="问题",
                              method="方法", conclusion="结论", details="细节")
                for it in fresh}

    def fake_deep(llm, it, text):
        calls["dive_texts"].append((it.id, text))
        if not dive_ok:
            raise ValueError("boom")
        return DeepDive(problem_definition="pd", fulltext=text is not None)

    def fake_pdf(http, aid, dest):
        calls["pdf"].append(aid)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"%PDF")
        return True

    monkeypatch.setattr(seeds, "fetch_by_id", fake_fetch_by_id)
    monkeypatch.setattr(seeds, "stage1", fake_stage1)
    monkeypatch.setattr(seeds, "deep_dive", fake_deep)
    monkeypatch.setattr(seeds, "download_pdf", fake_pdf)
    monkeypatch.setattr(seeds, "fetch_html", lambda http, aid: text_full)
    return calls


def test_process_inbox_happy_path(tmp_repo, monkeypatch):
    items = [_seed_item(1), _seed_item(2)]
    calls = _patch_pipeline(monkeypatch, items)
    _write_inbox(tmp_repo, "# 冷启动\nhttps://arxiv.org/abs/2305.00001\n2305.00002\n")

    out = seeds.process_inbox(tmp_repo, TOPICS, today=TODAY)

    assert out == tmp_repo / "raw/seeds/2026-11-01.md"
    md = out.read_text(encoding="utf-8")
    assert md.startswith("# 种子库 · 2026-11-01\n")
    assert "### [9] seed paper" in md            # 钦定分 9，非 stage1 的 5
    assert "## 待沉淀清单" in md
    assert "arxiv:2305.00001 — seed paper" in md
    lines = (tmp_repo / "raw/arxiv/index.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0]) == {"id": "arxiv:2305.00001", "date_seen": "2026-11-01",
                                    "score": 9, "status": "digested", "has_pdf": True,
                                    "version": "v2", "origin": "seed"}
    assert json.loads(lines[1])["id"] == "arxiv:2305.00002"
    assert (tmp_repo / "raw/arxiv/pdf/2026-11/2305.00001.pdf").exists()
    # 收件箱清空（成功行移除，注释行保留策略见 write_inbox：无失败则只剩注释）
    assert (tmp_repo / "raw/inbox.txt").read_text(encoding="utf-8") == "# 冷启动\n"


def test_process_inbox_skips_ids_already_in_ledger(tmp_repo, monkeypatch):
    (tmp_repo / "raw/arxiv").mkdir(parents=True, exist_ok=True)
    (tmp_repo / "raw/arxiv/index.jsonl").write_text(
        json.dumps({"id": "arxiv:2305.00001", "date_seen": "2026-10-30", "score": 7,
                    "status": "digested", "has_pdf": False, "version": "v1"}) + "\n",
        encoding="utf-8")
    items = [_seed_item(1), _seed_item(2)]
    calls = _patch_pipeline(monkeypatch, items)
    _write_inbox(tmp_repo, "2305.00001\n2305.00002\n")

    out = seeds.process_inbox(tmp_repo, TOPICS, today=TODAY)

    assert "已在账本，跳过：2305.00001" in out.read_text(encoding="utf-8")
    assert calls["dive_texts"][0][0] == "arxiv:2305.00002"  # 只有新 id 进深挖
    lines = (tmp_repo / "raw/arxiv/index.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert json.loads(lines[1])["id"] == "arxiv:2305.00002"
    assert (tmp_repo / "raw/inbox.txt").read_text(encoding="utf-8") == ""  # 两行都移除


def test_process_inbox_html_404_falls_back_to_docling(tmp_repo, monkeypatch):
    items = [_seed_item(1)]
    calls = _patch_pipeline(monkeypatch, items, text_full=None)  # fetch_html → None

    def fake_docling(pdf_path):
        calls["docling"] = str(pdf_path)
        return "docling 转出的全文"

    monkeypatch.setattr(seeds, "_fulltext_via_docling", fake_docling)
    _write_inbox(tmp_repo, "2305.00001\n")

    seeds.process_inbox(tmp_repo, TOPICS, today=TODAY)

    assert calls["dive_texts"] == [("arxiv:2305.00001", "docling 转出的全文")]
    assert calls["docling"].endswith("2305.00001.pdf")


def test_process_inbox_abstract_only_when_docling_unavailable(tmp_repo, monkeypatch):
    items = [_seed_item(1)]
    calls = _patch_pipeline(monkeypatch, items, text_full=None)
    monkeypatch.setattr(seeds, "_fulltext_via_docling", lambda pdf: None)
    _write_inbox(tmp_repo, "2305.00001\n")

    out = seeds.process_inbox(tmp_repo, TOPICS, today=TODAY)

    assert calls["dive_texts"] == [("arxiv:2305.00001", None)]  # 摘要深挖
    md = out.read_text(encoding="utf-8")
    assert "全文不可达（仅摘要深挖）：2305.00001" in md
    assert "基于摘要" in md  # digest 折叠头标注


def test_process_inbox_item_failure_keeps_line(tmp_repo, monkeypatch):
    items = [_seed_item(1), _seed_item(2)]

    def fake_deep(llm, it, text):
        if it.id == "arxiv:2305.00001":
            raise ValueError("boom")
        return DeepDive(problem_definition="pd")

    calls = _patch_pipeline(monkeypatch, items)
    monkeypatch.setattr(seeds, "deep_dive", fake_deep)
    _write_inbox(tmp_repo, "2305.00001\n2305.00002\n")

    seeds.process_inbox(tmp_repo, TOPICS, today=TODAY)

    lines = (tmp_repo / "raw/arxiv/index.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(l)["id"] for l in lines] == ["arxiv:2305.00002"]  # 失败篇不入账
    assert (tmp_repo / "raw/inbox.txt").read_text(encoding="utf-8") == "2305.00001\n"


def test_process_inbox_missing_id_kept_for_retry(tmp_repo, monkeypatch):
    items = [_seed_item(2)]  # API 只返回 00002，请求里的 00001 缺失
    _patch_pipeline(monkeypatch, items)
    _write_inbox(tmp_repo, "2305.00001\n2305.00002\n")

    out = seeds.process_inbox(tmp_repo, TOPICS, today=TODAY)

    assert "API 未返回（保留重试）：2305.00001" in out.read_text(encoding="utf-8")
    assert (tmp_repo / "raw/inbox.txt").read_text(encoding="utf-8") == "2305.00001\n"


def test_process_inbox_fetch_error_keeps_everything(tmp_repo, monkeypatch):
    from pipeline.sources.arxiv import ArxivFetchError
    _patch_pipeline(monkeypatch, [], fetch_error=ArxivFetchError("down"))
    _write_inbox(tmp_repo, "2305.00001\n")

    assert seeds.process_inbox(tmp_repo, TOPICS, today=TODAY) is None
    assert (tmp_repo / "raw/inbox.txt").read_text(encoding="utf-8") == "2305.00001\n"
    assert not (tmp_repo / "raw/seeds").exists()


def test_process_inbox_missing_file_is_noop(tmp_repo, monkeypatch):
    assert seeds.process_inbox(tmp_repo, TOPICS, today=TODAY) is None
    assert not (tmp_repo / "raw/seeds").exists()
    assert not (tmp_repo / "raw/arxiv/index.jsonl").exists()


def test_process_inbox_second_batch_appends_without_rewrite(tmp_repo, monkeypatch):
    sentinel = tmp_repo / "raw/seeds/2026-11-01.md"
    sentinel.parent.mkdir(parents=True, exist_ok=True)
    sentinel.write_text("# 既有种子存档 不得被覆盖\n", encoding="utf-8")

    items = [_seed_item(1)]
    _patch_pipeline(monkeypatch, items)
    _write_inbox(tmp_repo, "2305.00001\n")

    out = seeds.process_inbox(tmp_repo, TOPICS, today=TODAY)

    md = out.read_text(encoding="utf-8")
    assert md.startswith("# 既有种子存档 不得被覆盖\n")          # 已有内容原样
    assert "## 追加批次 " in md and "（1 篇）" in md                # 批次节标题
    assert "### [9] seed paper" in md                              # 本批内容
    assert md.index("不得被覆盖") < md.index("## 追加批次")         # 顺序：旧在前
    assert not sentinel.with_suffix(".md.tmp").exists()


def test_process_inbox_empty_views_notes_only_still_writes(tmp_repo, monkeypatch):
    """全部 skip/缺失时也要留痕（注意区）。"""
    (tmp_repo / "raw/arxiv").mkdir(parents=True, exist_ok=True)
    (tmp_repo / "raw/arxiv/index.jsonl").write_text(
        json.dumps({"id": "arxiv:2305.00001", "date_seen": "2026-10-30", "score": 7,
                    "status": "digested", "has_pdf": False, "version": "v1"}) + "\n",
        encoding="utf-8")
    _patch_pipeline(monkeypatch, [])
    _write_inbox(tmp_repo, "2305.00001\n")

    out = seeds.process_inbox(tmp_repo, TOPICS, today=TODAY)

    md = out.read_text(encoding="utf-8")
    assert "已在账本，跳过：2305.00001" in md
