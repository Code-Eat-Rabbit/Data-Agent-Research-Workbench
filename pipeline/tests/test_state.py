import json

from pipeline.state import append_records, load_ledger


def test_load_missing_file_returns_empty(tmp_path):
    assert load_ledger(tmp_path / "index.jsonl") == {}


def test_append_then_load(tmp_path):
    ledger = tmp_path / "index.jsonl"
    fresh = append_records(ledger, [
        {"id": "arxiv:1", "date_seen": "2026-10-31", "score": 9,
         "status": "digested", "has_pdf": True, "version": "v1"},
        {"id": "arxiv:2", "date_seen": "2026-10-31", "score": 3,
         "status": "digested", "has_pdf": False, "version": None},
    ])
    assert len(fresh) == 2
    loaded = load_ledger(ledger)
    assert loaded["arxiv:1"]["score"] == 9
    assert len(ledger.read_text(encoding="utf-8").splitlines()) == 2


def test_append_is_idempotent_on_duplicate_ids(tmp_path):
    ledger = tmp_path / "index.jsonl"
    append_records(ledger, [{"id": "arxiv:1", "status": "digested"}])
    fresh = append_records(ledger, [{"id": "arxiv:1", "status": "digested"},
                                    {"id": "arxiv:2", "status": "digested"}])
    assert [r["id"] for r in fresh] == ["arxiv:2"]
    lines = [json.loads(l) for l in ledger.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 2


def test_append_creates_parent_dirs(tmp_path):
    ledger = tmp_path / "raw/arxiv/index.jsonl"
    append_records(ledger, [{"id": "x", "status": "digested"}])
    assert ledger.exists()


def test_load_ledger_skips_corrupt_lines(tmp_path, caplog):
    p = tmp_path / "index.jsonl"
    p.write_text('{"id": "a", "status": "digested"}\nnot json\n\nmissing-id-line-json\n{"id": "b"}\n',
                 encoding="utf-8")
    ledger = load_ledger(p)
    assert set(ledger) == {"a", "b"}
    assert any("坏行" in r.message for r in caplog.records)


def test_load_ledger_skips_valid_json_without_id(tmp_path, caplog):
    p = tmp_path / "index.jsonl"
    p.write_text('{"id": "a"}\n42\n[1, 2]\n{"no_id": true}\n', encoding="utf-8")
    # 42/[1,2] 走 TypeError，{"no_id": true} 走 KeyError：三者均跳过且告警
    assert load_ledger(p) == {"a": {"id": "a"}}
    assert any("坏行" in r.message for r in caplog.records)


def test_append_records_dedupes_within_batch(tmp_path):
    p = tmp_path / "index.jsonl"
    fresh = append_records(p, [
        {"id": "arxiv:1", "status": "digested"},
        {"id": "arxiv:1", "status": "digested", "score": 9},
        {"id": "arxiv:2", "status": "digested"},
    ])
    assert [r["id"] for r in fresh] == ["arxiv:1", "arxiv:2"]
    assert len(p.read_text(encoding="utf-8").splitlines()) == 2
