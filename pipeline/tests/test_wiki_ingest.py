from datetime import date
import json

import respx
import yaml
from httpx import Response

from pipeline.config import load_topics
from pipeline.wiki import sync_wiki
from pipeline.wiki_ingest import (
    extract_source_paper,
    ingest_pending_wiki,
    merge_concept_page,
    render_new_concept,
    render_paper_card,
)
from tests.conftest import TOPICS_YAML

CHAT_URL = "https://api.deepseek.com/chat/completions"


def test_extract_source_paper_reads_deep_dive_section(tmp_path):
    src = tmp_path / "2026-12-13.md"
    src.write_text(
        "# 种子库 · 2026-12-13\n\n"
        "### [9] From Solving Data Tasks to Learning a Data Space\n\n"
        "**速览**：提出 FDABench2 · **链接**：https://arxiv.org/abs/2612.16865\n\n"
        "**问题定义**：现有基准独立评测单次查询。\n",
        encoding="utf-8",
    )
    out = extract_source_paper(src, "2612.16865")
    assert out is not None
    title, body = out
    assert title == "From Solving Data Tasks to Learning a Data Space"
    assert "FDABench2" in body
    assert extract_source_paper(src, "9999.99999") is None


def test_render_paper_card_escapes_yaml_title_and_includes_required_sections():
    text = render_paper_card(
        arxiv_id="2612.16865",
        title='From A: "Learning" a Data Space',
        score=9,
        date_ingested=date(2026, 12, 13),
        source_rel="raw/seeds/2026-12-13.md",
        version="v1",
        concepts=["agent-benchmark", "data-science-agent"],
        sections={
            "tldr": "提出 FDABench2。",
            "problem": "现有基准不测学习能力。",
            "method_pipeline": "1. 构建数据空间；2. 控制实验。",
            "key_design_choices": "- 反馈感知构建。",
            "experiments": "- 15 个数据空间，742 查询。",
            "reproduction": "- 需自备模型接口。",
            "related_differences": "- vs [[2411.07763]] 强调持续学习。",
            "limitations": "- 数据空间变化仍具挑战。",
        },
    )
    front = text.split("---\n", 2)
    assert len(front) == 3 and front[0] == ""
    data = yaml.safe_load(front[1])
    assert data["type"] == "paper"
    assert data["title"] == 'From A: "Learning" a Data Space'
    assert data["arxiv_id"] == "2612.16865"
    assert data["score"] == 9
    assert data["sources"] == ["raw/seeds/2026-12-13.md"]
    assert data["concepts"] == ["[[agent-benchmark]]", "[[data-science-agent]]"]
    for heading in (
        "## TL;DR",
        "## 问题",
        "## 方法管线",
        "## 关键设计选择",
        "## 实验",
        "## 复现要点",
        "## 与相关工作的差异",
        "## 局限",
        "## 链接",
    ):
        assert heading in front[2]
    assert "https://arxiv.org/abs/2612.16865（v1）" in front[2]


def test_render_new_concept_and_merge_concept_preserves_definition_and_existing_papers():
    created_page = render_new_concept(
        slug="data-space-learning",
        title="Data Space Learning",
        created=date(2026, 12, 13),
        definition="数据智能体在持续工作负载下复用经验并适应数据空间变化的能力。",
        understanding=["经验复用可显著降低工具调用成本（[[2612.16865]]）。"],
        open_questions=["如何在数据空间变化后自动淘汰过期经验？"],
        first_paper=("2612.16865", "FDABench2：首次系统评测数据智能体的学习能力"),
    )
    front = created_page.split("---\n", 2)
    meta = yaml.safe_load(front[1])
    assert meta == {
        "type": "concept",
        "title": "Data Space Learning",
        "created": date(2026, 12, 13),
    }
    assert "- [[2612.16865]] — FDABench2：首次系统评测数据智能体的学习能力" in created_page

    merged = merge_concept_page(
        created_page,
        arxiv_id="2612.99999",
        note="补充经验检索机制",
        understanding=["经验复用可显著降低工具调用成本（[[2612.16865]]）。", "新认识（[[2612.99999]]）。"],
        open_questions=["如何在数据空间变化后自动淘汰过期经验？", "新问题？"],
    )
    assert "数据智能体在持续工作负载下复用经验并适应数据空间变化的能力。" in merged
    assert "- [[2612.16865]] — FDABench2：首次系统评测数据智能体的学习能力" in merged
    assert "- [[2612.99999]] — 补充经验检索机制" in merged
    assert "- 新认识（[[2612.99999]]）。" in merged
    assert "- 新问题？" in merged

    # When understanding/open_questions are None, original sections stay intact
    fallback = merge_concept_page(
        created_page,
        arxiv_id="2612.99999",
        note="补充经验检索机制",
        understanding=None,
        open_questions=None,
    )
    assert "- 经验复用可显著降低工具调用成本（[[2612.16865]]）。" in fallback
    assert "- [[2612.99999]] — 补充经验检索机制" in fallback


def _llm_resp(obj):
    return Response(200, json={"choices": [{"message": {"content": json.dumps(obj, ensure_ascii=False)}}]})


def _setup_wiki_repo(tmp_repo, *, score=8, origin=None, create_source=True):
    (tmp_repo / "config/topics.yaml").write_text(TOPICS_YAML, encoding="utf-8")
    (tmp_repo / "wiki/papers").mkdir(parents=True, exist_ok=True)
    (tmp_repo / "wiki/concepts").mkdir(parents=True, exist_ok=True)
    (tmp_repo / "raw/seeds").mkdir(parents=True, exist_ok=True)
    (tmp_repo / "wiki/concepts/agent-benchmark.md").write_text(
        "---\n"
        "type: concept\n"
        "title: agent-benchmark\n"
        "created: 2026-11-01\n"
        "---\n\n"
        "## 定义\n\n"
        "评估数据智能体的基准与评测方法学。\n\n"
        "## 当前认识\n\n"
        "- 任务越接近真实工作流，成功率越低（[[2411.07763]]）。\n\n"
        "## 关键论文\n\n"
        "- [[2411.07763]] — Spider 2.0\n\n"
        "## 开放问题\n\n"
        "- 如何避免评测集泄漏？\n",
        encoding="utf-8",
    )
    # Seed one existing paper referenced by agent-benchmark so sync_wiki(check=True) is valid
    (tmp_repo / "raw/seeds/2026-11-01.md").write_text(
        "# 种子库 · 2026-11-01\n\n"
        "### [9] Spider 2.0\n\n"
        "**速览**：企业级基准 · **链接**：https://arxiv.org/abs/2411.07763\n",
        encoding="utf-8",
    )
    (tmp_repo / "wiki/papers/2411.07763.md").write_text(
        render_paper_card(
            arxiv_id="2411.07763",
            title="Spider 2.0",
            score=9,
            date_ingested=date(2026, 11, 1),
            source_rel="raw/seeds/2026-11-01.md",
            version="v1",
            concepts=["agent-benchmark"],
            sections={"tldr": "企业级基准"},
        ),
        encoding="utf-8",
    )
    records = [
        {"id": "arxiv:2411.07763", "date_seen": "2026-11-01", "score": 9, "status": "ingested", "version": "v1", "origin": "seed"},
    ]
    rec = {"id": "arxiv:2612.16865", "date_seen": "2026-12-13", "score": score, "status": "digested", "version": "v1"}
    if origin:
        rec["origin"] = origin
    records.append(rec)
    (tmp_repo / "raw/arxiv/index.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records),
        encoding="utf-8",
    )
    if create_source:
        folder = "seeds" if origin == "seed" else "daily"
        (tmp_repo / f"raw/{folder}/2026-12-13.md").write_text(
            "# 日报 · 2026-12-13\n\n"
            "### [8] From Solving Data Tasks to Learning a Data Space\n\n"
            "**速览**：提出 FDABench2 · **链接**：https://arxiv.org/abs/2612.16865\n\n"
            "**问题定义**：现有基准不测持续学习能力。\n",
            encoding="utf-8",
        )
    return load_topics(tmp_repo / "config/topics.yaml")


@respx.mock
def test_ingest_pending_wiki_creates_card_and_updates_existing_concept(tmp_repo, monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    topics = _setup_wiki_repo(tmp_repo, score=8)
    card_json = {
        "concepts": ["agent-benchmark"],
        "new_concepts": [],
        "sections": {
            "tldr": "提出 FDABench2 评测数据智能体学习能力。",
            "problem": "现有基准独立评测单次查询。",
            "method_pipeline": "1. 构建 15 个企业数据空间；2. 控制经验变量评测。",
            "key_design_choices": "- 反馈感知构建。",
            "experiments": "- 13 个前沿 LLM，复用过程可降 81% 工具调用。",
            "reproduction": "- 需配置模型接口与数据空间。",
            "related_differences": "- vs [[2411.07763]]（Spider 2.0）增加跨查询学习评测。",
            "limitations": "- 数据空间变化后准确率仍低。",
        },
        "concept_notes": {"agent-benchmark": "FDABench2：首次系统评测数据智能体在数据空间中的学习能力"},
    }
    merge_json = {
        "current_understanding": [
            "任务越接近真实工作流，成功率越低（[[2411.07763]]）。",
            "评测正从单次任务扩展到跨工作负载的持续学习与适应能力（[[2612.16865]]）。",
        ],
        "open_questions": [
            "如何避免评测集泄漏？",
            "数据空间发生 schema/业务变化时如何评测过期经验淘汰？",
        ],
    }
    route = respx.post(CHAT_URL)
    route.side_effect = [_llm_resp(card_json), _llm_resp(merge_json)]

    ingested = ingest_pending_wiki(tmp_repo, topics, today=date(2026, 12, 13))
    assert ingested == ["2612.16865"]
    card_path = tmp_repo / "wiki/papers/2612.16865.md"
    assert card_path.exists()
    assert "FDABench2" in card_path.read_text(encoding="utf-8")

    concept_text = (tmp_repo / "wiki/concepts/agent-benchmark.md").read_text(encoding="utf-8")
    assert "评估数据智能体的基准与评测方法学。" in concept_text
    assert "- [[2411.07763]] — Spider 2.0" in concept_text
    assert "- [[2612.16865]] — FDABench2：首次系统评测数据智能体在数据空间中的学习能力" in concept_text
    assert "持续学习与适应能力（[[2612.16865]]）" in concept_text
    sync_wiki(tmp_repo, check=True)


@respx.mock
def test_ingest_pending_wiki_creates_new_concept_when_proposed(tmp_repo, monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    topics = _setup_wiki_repo(tmp_repo, score=9, origin="seed")
    card_json = {
        "concepts": ["data-space-learning"],
        "new_concepts": [
            {
                "slug": "data-space-learning",
                "title": "Data Space Learning",
                "definition": "数据智能体在持续工作负载下积累并更新数据空间经验的能力。",
                "current_understanding": ["过程复用可大幅降低工具调用和成本（[[2612.16865]]）。"],
                "open_questions": ["如何在数据空间变更时避免错误迁移旧经验？"],
            }
        ],
        "sections": {"tldr": "提出 FDABench2。"},
        "concept_notes": {"data-space-learning": "FDABench2：定义数据空间学习三类评测场景"},
    }
    respx.post(CHAT_URL).mock(return_value=_llm_resp(card_json))

    ingested = ingest_pending_wiki(tmp_repo, topics, today=date(2026, 12, 13))
    assert ingested == ["2612.16865"]
    assert (tmp_repo / "wiki/concepts/data-space-learning.md").exists()
    assert (tmp_repo / "wiki/papers/2612.16865.md").exists()
    sync_wiki(tmp_repo, check=True)


@respx.mock
def test_ingest_pending_wiki_never_overwrites_existing_paper_card(tmp_repo, monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    topics = _setup_wiki_repo(tmp_repo, score=9)
    manual = "MANUAL PR OVERRIDE CONTENT\n"
    (tmp_repo / "wiki/papers/2612.16865.md").write_text(manual, encoding="utf-8")
    route = respx.post(CHAT_URL).mock(return_value=_llm_resp({}))

    assert ingest_pending_wiki(tmp_repo, topics, today=date(2026, 12, 13)) == []
    assert route.call_count == 0
    assert (tmp_repo / "wiki/papers/2612.16865.md").read_text(encoding="utf-8") == manual


@respx.mock
def test_ingest_pending_wiki_degrades_gracefully_on_concept_merge_error(tmp_repo, monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    topics = _setup_wiki_repo(tmp_repo, score=8)
    card_json = {
        "concepts": ["agent-benchmark"],
        "new_concepts": [],
        "sections": {"tldr": "提出 FDABench2。"},
        "concept_notes": {"agent-benchmark": "FDABench2 评测学习能力"},
    }
    route = respx.post(CHAT_URL)
    route.side_effect = [_llm_resp(card_json), Response(500)]

    ingested = ingest_pending_wiki(tmp_repo, topics, today=date(2026, 12, 13))
    assert ingested == ["2612.16865"]
    concept_text = (tmp_repo / "wiki/concepts/agent-benchmark.md").read_text(encoding="utf-8")
    assert "任务越接近真实工作流，成功率越低（[[2411.07763]]）。" in concept_text
    assert "- [[2612.16865]] — FDABench2 评测学习能力" in concept_text
    sync_wiki(tmp_repo, check=True)


@respx.mock
def test_ingest_pending_wiki_rolls_back_on_validation_failure(tmp_repo, monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    topics = _setup_wiki_repo(tmp_repo, score=8)
    bad_json = {
        "concepts": ["Bad_Slug"],
        "new_concepts": [],
        "sections": {"tldr": "提出 FDABench2。"},
        "concept_notes": {},
    }
    respx.post(CHAT_URL).mock(return_value=_llm_resp(bad_json))

    assert ingest_pending_wiki(tmp_repo, topics, today=date(2026, 12, 13)) == []
    assert not (tmp_repo / "wiki/papers/2612.16865.md").exists()
    sync_wiki(tmp_repo, check=True)


def test_ingest_pending_wiki_skips_without_api_key_or_missing_source(tmp_repo, monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    topics = _setup_wiki_repo(tmp_repo, score=8)
    assert ingest_pending_wiki(tmp_repo, topics, today=date(2026, 12, 13)) == []
    assert not (tmp_repo / "wiki/papers/2612.16865.md").exists()

    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    topics_low = _setup_wiki_repo(tmp_repo, score=7)
    assert ingest_pending_wiki(tmp_repo, topics_low, today=date(2026, 12, 13)) == []

    topics_none = _setup_wiki_repo(tmp_repo, score=None)
    assert ingest_pending_wiki(tmp_repo, topics_none, today=date(2026, 12, 13)) == []

    topics_missing = _setup_wiki_repo(tmp_repo, score=9, create_source=False)
    (tmp_repo / "raw/daily/2026-12-13.md").unlink(missing_ok=True)
    assert ingest_pending_wiki(tmp_repo, topics_missing, today=date(2026, 12, 13)) == []
