from pipeline.config import Keyword
from pipeline.filter import keyword_score, normalize, select_candidates
from pipeline.sources.base import Item

KWS = [Keyword(term="text-to-SQL", weight=5), Keyword(term="LLM agent", weight=3),
       Keyword(term="数据分析", weight=3)]


def _item(i, text):
    return Item(id=f"arxiv:2610.0000{i}", source="arxiv", type="paper", title=text,
                authors=[], url="u", published_date="2026-10-31", abstract="")


def test_normalize_unifies_hyphens_and_case():
    assert normalize("Text-to-SQL") == "text to sql"
    assert normalize("  Data   Cleaning ") == "data cleaning"


def test_keyword_score_accumulates_weights():
    text = "An LLM agent for Text-to-SQL over warehouses"
    assert keyword_score(text, KWS) == 8  # 5 + 3


def test_keyword_score_chinese_term():
    assert keyword_score("面向数据分析的多智能体系统", KWS) == 3


def test_keyword_score_no_match_is_zero():
    assert keyword_score("provable rendezvous in population protocols", KWS) == 0


def test_select_candidates_threshold():
    items = [_item(1, "LLM agent for Text-to-SQL"),      # 8 ≥ 4 通过
             _item(2, "数据分析助手"),                     # 3 < 4 拒绝
             _item(3, "population protocols")]            # 0 拒绝
    got = select_candidates(items, KWS, min_weight=4)
    assert [it.id for it in got] == ["arxiv:2610.00001"]
