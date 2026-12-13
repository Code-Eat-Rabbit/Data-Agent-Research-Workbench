import pipeline.cli as cli
from tests.conftest import SOURCES_YAML, TOPICS_YAML


def _setup(tmp_repo, monkeypatch, order):
    (tmp_repo / "config/topics.yaml").write_text(TOPICS_YAML, encoding="utf-8")
    (tmp_repo / "config/sources.yaml").write_text(SOURCES_YAML, encoding="utf-8")
    monkeypatch.setattr(cli, "REPO_ROOT", tmp_repo)
    (tmp_repo / "config/seeds.yaml").write_text("papers: []")
    monkeypatch.setattr(cli, "sync_wiki", lambda repo, check=False: order.append("check" if check else "sync_wiki"))
    monkeypatch.setattr(cli, "build_readme", lambda *args: order.append("readme"))

    def fake_seeds(repo, topics, today=None):
        order.append("seeds")

    def fake_day(repo, topics, as_of=None):
        order.append("day")

    def fake_wiki_ingest(repo, topics, today=None):
        order.append("wiki_ingest")
        return []

    monkeypatch.setattr(cli, "process_seeds", fake_seeds)
    monkeypatch.setattr(cli, "run_day", fake_day)
    monkeypatch.setattr(cli, "ingest_pending_wiki", fake_wiki_ingest)


def test_cli_run_consumes_seeds_before_daily_and_wiki_ingest(tmp_repo, monkeypatch):
    order = []
    _setup(tmp_repo, monkeypatch, order)
    assert cli.main(["run"]) == 0
    assert order == ["seeds", "day", "wiki_ingest", "sync_wiki", "readme"]


def test_cli_backfill_consumes_seeds_before_days_and_wiki_ingest(tmp_repo, monkeypatch):
    order = []
    _setup(tmp_repo, monkeypatch, order)
    assert cli.main(["backfill", "--days", "1"]) == 0
    assert order == ["seeds", "day", "wiki_ingest", "sync_wiki", "readme"]


def test_cli_maintain_ingests_wiki_after_seeds(tmp_repo, monkeypatch):
    order = []
    _setup(tmp_repo, monkeypatch, order)
    assert cli.main(["maintain"]) == 0
    assert order == ["seeds", "wiki_ingest", "sync_wiki", "readme"]


def test_cli_readme_and_check_skip_wiki_ingest(tmp_repo, monkeypatch):
    order = []
    _setup(tmp_repo, monkeypatch, order)
    assert cli.main(["check"]) == 0
    assert order == ["check"]

    order.clear()
    assert cli.main(["readme"]) == 0
    assert order == ["sync_wiki", "readme"]
