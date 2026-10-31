from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]

TOPICS_YAML = """\
categories: [cs.DB, cs.AI, cs.CL, cs.LG, cs.SE]
keywords:
  - {term: text-to-SQL, w: 5}
  - {term: NL2SQL, w: 5}
  - {term: data agent, w: 5}
  - {term: data science agent, w: 4}
  - {term: LLM agent, w: 3}
  - {term: agent benchmark, w: 3}
  - {term: semantic layer, w: 4}
  - {term: data cleaning, w: 3}
  - {term: data discovery, w: 3}
  - {term: table reasoning, w: 4}
  - {term: text-to-data, w: 3}
  - {term: 数据分析, w: 3}
filter_min_weight: 4
deep_dive_threshold: 8
window_days: 3
"""

SOURCES_YAML = "sources:\n  arxiv: {enabled: true}\n"


@pytest.fixture
def tmp_repo(tmp_path):
    for sub in ("config", "raw/daily", "raw/arxiv/pdf"):
        (tmp_path / sub).mkdir(parents=True)
    return tmp_path
