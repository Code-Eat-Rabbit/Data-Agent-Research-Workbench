from pathlib import Path

import pipeline.cli as cli
from tests.conftest import SOURCES_YAML, TOPICS_YAML


def _setup(tmp_repo, monkeypatch, order):
    (tmp_repo / "config/topics.yaml").write_text(TOPICS_YAML, encoding="utf-8")
    (tmp_repo / "config/sources.yaml").write_text(SOURCES_YAML, encoding="utf-8")
    monkeypatch.setattr(cli, "REPO_ROOT", tmp_repo)

    def fake_inbox(repo, topics, today=None):
        order.append("inbox")

    def fake_day(repo, topics, as_of=None):
        order.append("day")

    monkeypatch.setattr(cli, "process_inbox", fake_inbox)
    monkeypatch.setattr(cli, "run_day", fake_day)


def test_cli_run_consumes_inbox_before_daily(tmp_repo, monkeypatch):
    order = []
    _setup(tmp_repo, monkeypatch, order)
    assert cli.main(["run"]) == 0
    assert order == ["inbox", "day"]


def test_cli_backfill_consumes_inbox_before_days(tmp_repo, monkeypatch):
    order = []
    _setup(tmp_repo, monkeypatch, order)
    assert cli.main(["backfill", "--days", "1"]) == 0
    assert order == ["inbox", "day"]
