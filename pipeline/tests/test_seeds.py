import json
import pytest
import pipeline.runner as runner
from datetime import date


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


def configure(repo, keys):
    path = repo / "config/seeds.yaml"
    path.write_text("papers:\n" + "".join(f'  - {{id: "{k}", reason: test}}\n' for k in keys))
    return path


@pytest.mark.parametrize("ids", [["2305.00001"] * 2, ["2300.00001"], ["bad"]])
def test_invalid_seeds(tmp_repo, ids):
    configure(tmp_repo, ids)
    with pytest.raises(ValueError):
        seeds.load_seeds(tmp_repo)


def test_retry_and_real_scores(tmp_repo, monkeypatch):
    config = configure(tmp_repo, ["2305.00001", "2305.00002"])
    original = config.read_text()
    calls = []

    def fetch(http, ids):
        calls.append(ids)
        return [_seed_item(len(calls))]

    monkeypatch.setattr(seeds, "fetch_by_id", fetch)
    monkeypatch.setattr(runner, "fetch_html", lambda *args: None)
    monkeypatch.setattr(runner, "stage1", lambda llm, items: {it.id: Stage1(score=5) for it in items})
    monkeypatch.setattr(runner, "deep_dive", lambda llm, item, text: DeepDive(fulltext=bool(text)))
    for _ in range(3):
        seeds.process_seeds(tmp_repo, TOPICS, today=TODAY)
    out = (tmp_repo / "raw/seeds/2026-11-01.md").read_text()
    assert calls == [["2305.00001", "2305.00002"], ["2305.00002"]]
    assert out.count("### [5] seed paper") == 2 and "追加批次" in out
    assert "基于摘要" in out and "PDF" not in out
    records = list(map(json.loads, (tmp_repo / "raw/arxiv/index.jsonl").read_text().splitlines()))
    assert len(records) == 2 and all(r["score"] == 5 and r["origin"] == "seed" for r in records)
    assert config.read_text() == original


def test_failed_dive_is_retryable(tmp_repo, monkeypatch):
    configure(tmp_repo, ["2305.00001"])
    monkeypatch.setattr(seeds, "fetch_by_id", lambda *args: [_seed_item(1)])
    monkeypatch.setattr(runner, "fetch_html", lambda *args: "<p>full</p>")
    monkeypatch.setattr(runner, "stage1", lambda *args: {"arxiv:2305.00001": Stage1(score=6)})
    monkeypatch.setattr(runner, "deep_dive", lambda *args: None)
    with pytest.raises(RuntimeError):
        seeds.process_seeds(tmp_repo, TOPICS)
    assert not (tmp_repo / "raw/arxiv/index.jsonl").exists()
