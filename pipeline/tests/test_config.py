from pathlib import Path

import pytest

from pipeline.config import ConfigError, load_sources, load_topics
from tests.conftest import SOURCES_YAML, TOPICS_YAML


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def test_load_topics_valid(tmp_path):
    topics = load_topics(_write(tmp_path, "topics.yaml", TOPICS_YAML))
    assert topics.categories[:3] == ["cs.DB", "cs.AI", "cs.CL"]
    assert topics.keywords[0].term == "text-to-SQL"
    assert topics.keywords[0].weight == 5
    assert topics.filter_min_weight == 4
    assert topics.deep_dive_threshold == 8
    assert topics.window_days == 3


def test_load_topics_missing_key_fails_fast(tmp_path):
    bad = TOPICS_YAML.replace("deep_dive_threshold: 8\n", "")
    with pytest.raises(ConfigError, match="deep_dive_threshold"):
        load_topics(_write(tmp_path, "topics.yaml", bad))


def test_load_topics_bad_keyword_rejected(tmp_path):
    bad = TOPICS_YAML.replace("  - {term: 数据分析, w: 3}", "  - {term: '', w: 0}")
    with pytest.raises(ConfigError, match="关键词条目"):
        load_topics(_write(tmp_path, "topics.yaml", bad))


def test_load_topics_threshold_out_of_range(tmp_path):
    bad = TOPICS_YAML.replace("deep_dive_threshold: 8", "deep_dive_threshold: 11")
    with pytest.raises(ConfigError, match="deep_dive_threshold"):
        load_topics(_write(tmp_path, "topics.yaml", bad))


def test_load_sources_enabled(tmp_path):
    cfg = load_sources(_write(tmp_path, "sources.yaml", SOURCES_YAML))
    assert cfg.enabled == ["arxiv"]


def test_load_sources_missing_section(tmp_path):
    with pytest.raises(ConfigError, match="sources"):
        load_sources(_write(tmp_path, "sources.yaml", "{}\n"))


def test_load_topics_categories_not_list(tmp_path):
    bad = TOPICS_YAML.replace(
        "categories: [cs.DB, cs.AI, cs.CL, cs.LG, cs.SE]", "categories: cs.DB")
    with pytest.raises(ConfigError, match="categories"):
        load_topics(_write(tmp_path, "topics.yaml", bad))


def test_load_topics_keyword_not_mapping(tmp_path):
    bad = TOPICS_YAML.replace("  - {term: 数据分析, w: 3}", "  - 数据分析")
    with pytest.raises(ConfigError, match="关键词条目"):
        load_topics(_write(tmp_path, "topics.yaml", bad))


def test_load_topics_filter_min_weight_type(tmp_path):
    bad = TOPICS_YAML.replace("filter_min_weight: 4", "filter_min_weight: high")
    with pytest.raises(ConfigError, match="filter_min_weight"):
        load_topics(_write(tmp_path, "topics.yaml", bad))


def test_load_topics_bool_weight_rejected(tmp_path):
    bad = TOPICS_YAML.replace("  - {term: 数据分析, w: 3}", "  - {term: 数据分析, w: true}")
    with pytest.raises(ConfigError, match="关键词条目"):
        load_topics(_write(tmp_path, "topics.yaml", bad))


def test_load_topics_missing_file(tmp_path):
    with pytest.raises(ConfigError, match="文件不存在"):
        load_topics(tmp_path / "nope.yaml")


def test_load_sources_entry_not_mapping(tmp_path):
    with pytest.raises(ConfigError, match="应为映射"):
        load_sources(_write(tmp_path, "sources.yaml", "sources:\n  arxiv: true\n"))
