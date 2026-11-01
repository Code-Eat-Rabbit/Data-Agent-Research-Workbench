import httpx
import pytest
import respx
from httpx import Response
from pathlib import Path

import pipeline.sources.arxiv as arxiv_mod
from pipeline.config import Keyword, Topics
from pipeline.sources.arxiv import (
    ArxivFetchError,
    build_query,
    fetch_window,
    parse_atom,
)

FIXTURE = httpx.Response(200, text=(
    Path(__file__).parent / "fixtures/atom_sample.xml"
).read_text(encoding="utf-8"))

TOPICS = Topics(categories=["cs.DB", "cs.AI", "cs.CL"], keywords=[Keyword("data agent", 5)],
                filter_min_weight=4, deep_dive_threshold=8, window_days=3)


def _no_sleep(monkeypatch):
    monkeypatch.setattr(arxiv_mod.time, "sleep", lambda s: None)


def test_build_query_categories_and_window():
    q = build_query(["cs.DB", "cs.AI"], "202610290000", "202610312359")
    assert q == ("(cat:cs.DB OR cat:cs.AI) AND "
                 "submittedDate:[202610290000 TO 202610312359]")


def test_parse_atom_extracts_items():
    items = parse_atom(FIXTURE.text)
    assert len(items) == 2
    first = items[0]
    assert first.id == "arxiv:2610.11111"
    assert first.version == "v1"
    assert first.title == "Spider-Agent: A Data Agent for Text-to-SQL Benchmarks"
    assert first.authors == ["Alice Zhang", "Bob Li"]
    assert first.url == "https://arxiv.org/abs/2610.11111"
    assert first.published_date == "2026-10-30"
    assert "BIRD benchmark" in first.abstract
    assert items[1].version == "v2"


@respx.mock
def test_fetch_window_retries_then_succeeds(monkeypatch):
    _no_sleep(monkeypatch)
    route = respx.get("https://export.arxiv.org/api/query")
    route.side_effect = [
        Response(500),
        httpx.Response(200, text=FIXTURE.text),
    ]
    items = fetch_window(httpx.Client(), TOPICS, "202610290000", "202610312359")
    assert len(items) == 2


@respx.mock
def test_fetch_window_raises_after_retries(monkeypatch):
    _no_sleep(monkeypatch)
    respx.get("https://export.arxiv.org/api/query").mock(
        return_value=Response(500))
    with pytest.raises(ArxivFetchError):
        fetch_window(httpx.Client(), TOPICS, "202610290000", "202610312359")


@respx.mock
def test_fetch_window_malformed_xml_degrades_to_fetch_error(monkeypatch):
    _no_sleep(monkeypatch)
    respx.get("https://export.arxiv.org/api/query").mock(
        return_value=Response(200, text="<feed>truncated"))
    with pytest.raises(ArxivFetchError):
        fetch_window(httpx.Client(), TOPICS, "202610290000", "202610312359")
