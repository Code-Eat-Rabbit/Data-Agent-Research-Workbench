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
