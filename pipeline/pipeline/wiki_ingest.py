"""自动将精选/补录论文沉淀为 Wiki 知识卡并增量更新主题页。"""

import json
import logging
import re
from datetime import date
from pathlib import Path

import httpx

from .config import Topics
from .enrich import DeepSeekClient, LLMUnavailable
from .readme import _entries
from .state import load_ledger
from .wiki import load_wiki, sync_wiki

log = logging.getLogger(__name__)

SLUG_RE = re.compile(r"^[a-z0-9-]+$")

PAPER_CARD_SYSTEM = (
    "你是 Data Agent 研究知识库维护助手。基于给定论文的归档分析文本、现有研究主题列表和已有论文列表，"
    "输出一个 JSON 对象，用于生成正式论文知识卡。字段要求：\n"
    "- concepts: 字符串数组，至少 1 个主题 slug（仅小写英文字母、数字和连字符）。"
    "优先归入现有主题；只有现有主题确实无法覆盖时才在 new_concepts 中定义新主题并在此引用。\n"
    "- new_concepts: 数组（通常为空数组），每项为对象，含 slug、title、definition、"
    "current_understanding（字符串数组）、open_questions（字符串数组）。\n"
    "- sections: 对象，含 tldr、problem、method_pipeline、key_design_choices、"
    "experiments、reproduction、related_differences、limitations 八个字符串字段。"
    "全部用中文、专业术语保留英文；写清数据集、指标、基线、适用条件与局限，未知项注明未披露；"
    "在 related_differences 中如与已有论文相关可用 [[arxiv_id]] 引用。\n"
    "- concept_notes: 对象，键为 concepts 中的 slug，值为一句话说明该论文对该主题的价值。\n"
    "只输出 JSON。"
)

CONCEPT_MERGE_SYSTEM = (
    "你是 Data Agent 研究知识库维护助手。你将收到某个研究主题页的当前内容，以及一篇刚归入该主题的新论文知识卡。"
    "请增量融合新论文的贡献与结论，输出 JSON 对象，包含两个字符串数组：\n"
    "- current_understanding: 更新后的「当前认识」要点列表（保留原有有效结论与 [[arxiv_id]] 引用，融入新论文结论，避免重复与膨胀）。\n"
    "- open_questions: 更新后的「开放问题」列表（保留尚未解决的原有问题，必要时补充新问题）。\n"
    "全部用中文、专业术语保留英文。只输出 JSON。"
)


def _bullets(items: list[str]) -> str:
    lines = []
    for raw in items:
        text = str(raw).strip()
        if not text:
            continue
        if text.startswith("- "):
            lines.append(text)
        else:
            lines.append(f"- {text}")
    return "\n".join(lines)


def _clean_note(note: str, fallback: str) -> str:
    text = " ".join(str(note or "").split()).strip()
    return text or fallback


def _extract_definition(concept_path: Path) -> str:
    text = concept_path.read_text(encoding="utf-8")
    if "## 定义\n" not in text or "## 当前认识\n" not in text:
        return ""
    return text.split("## 定义\n", 1)[1].split("## 当前认识\n", 1)[0].strip()


def extract_source_paper(source_path: Path, arxiv_id: str) -> tuple[str, str] | None:
    """从日报或补录存档中提取指定 arXiv ID 的标题与正文。"""
    if not source_path.exists():
        return None
    text = source_path.read_text(encoding="utf-8")
    for key, title, _summary, body in _entries(text):
        if key == arxiv_id:
            return title, body
    return None


def render_paper_card(
    arxiv_id: str,
    title: str,
    score: int,
    date_ingested: date,
    source_rel: str,
    version: str | None,
    concepts: list[str],
    sections: dict[str, str],
) -> str:
    """确定性渲染符合 wiki.py 规范的论文知识卡。"""
    url = f"https://arxiv.org/abs/{arxiv_id}"
    concept_list = ", ".join(f'"[[{slug}]]"' for slug in concepts)
    version_suffix = f"（{version}）" if version else ""
    sec = lambda key, default="未披露": (str(sections.get(key) or "").strip() or default)
    lines = [
        "---",
        "type: paper",
        f"title: {json.dumps(title, ensure_ascii=False)}",
        f'arxiv_id: "{arxiv_id}"',
        "source: arxiv",
        f"score: {score}",
        f"date_ingested: {date_ingested.isoformat()}",
        f"url: {url}",
        f"sources: [{source_rel}]",
        f"concepts: [{concept_list}]",
        "---",
        "",
        "## TL;DR",
        "",
        sec("tldr"),
        "",
        "## 问题",
        "",
        sec("problem"),
        "",
        "## 方法管线",
        "",
        sec("method_pipeline"),
        "",
        "## 关键设计选择",
        "",
        sec("key_design_choices"),
        "",
        "## 实验",
        "",
        sec("experiments"),
        "",
        "## 复现要点",
        "",
        sec("reproduction"),
        "",
        "## 与相关工作的差异",
        "",
        sec("related_differences"),
        "",
        "## 局限",
        "",
        sec("limitations"),
        "",
        "## 链接",
        "",
        f"- arxiv: {url}{version_suffix}",
        "",
    ]
    return "\n".join(lines)


def render_new_concept(
    slug: str,
    title: str,
    created: date,
    definition: str,
    understanding: list[str],
    open_questions: list[str],
    first_paper: tuple[str, str],
) -> str:
    """确定性渲染新建主题页。"""
    if not SLUG_RE.fullmatch(slug):
        raise ValueError(f"非法主题 slug：{slug}")
    pid, note = first_paper
    lines = [
        "---",
        "type: concept",
        f"title: {json.dumps(title.strip() or slug, ensure_ascii=False)}",
        f"created: {created.isoformat()}",
        "---",
        "",
        "## 定义",
        "",
        definition.strip() or f"{title.strip() or slug} 相关研究方向。",
        "",
        "## 当前认识",
        "",
        _bullets(understanding) or f"- 待结合 [[{pid}]] 等后续工作持续补充。",
        "",
        "## 关键论文",
        "",
        f"- [[{pid}]] — {_clean_note(note, pid)}",
        "",
        "## 开放问题",
        "",
        _bullets(open_questions) or "- 待进一步研究。",
        "",
    ]
    return "\n".join(lines)


def merge_concept_page(
    existing_text: str,
    arxiv_id: str,
    note: str,
    understanding: list[str] | None,
    open_questions: list[str] | None,
) -> str:
    """增量更新已有主题页：强制保留头部、定义及旧的关键论文条目。"""
    before_cur, rest = existing_text.split("## 当前认识\n", 1)
    cur_body, rest = rest.split("## 关键论文\n", 1)
    papers_body, open_body = rest.split("## 开放问题\n", 1)

    new_cur = _bullets(understanding) if understanding else cur_body.strip()
    if not new_cur:
        new_cur = cur_body.strip()

    paper_lines = [line for line in papers_body.splitlines() if line.strip()]
    has_paper = any(re.match(rf"^- \[\[{re.escape(arxiv_id)}\]\]", line) for line in paper_lines)
    if not has_paper:
        paper_lines.append(f"- [[{arxiv_id}]] — {_clean_note(note, arxiv_id)}")

    new_open = _bullets(open_questions) if open_questions else open_body.strip()
    if not new_open:
        new_open = open_body.strip()

    return (
        f"{before_cur}## 当前认识\n\n{new_cur}\n\n"
        f"## 关键论文\n\n" + "\n".join(paper_lines) + "\n\n"
        f"## 开放问题\n\n{new_open}\n"
    )


def _restore(snapshots: dict[Path, str | None]) -> None:
    for path, content in snapshots.items():
        if content is None:
            path.unlink(missing_ok=True)
        else:
            path.write_text(content, encoding="utf-8")


def _write_tracked(snapshots: dict[Path, str | None], path: Path, content: str) -> None:
    if path not in snapshots:
        snapshots[path] = path.read_text(encoding="utf-8") if path.exists() else None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _ingest_one(
    repo: Path,
    llm: DeepSeekClient,
    arxiv_id: str,
    record: dict,
    today: date,
) -> bool:
    origin = "seeds" if record.get("origin") == "seed" else "daily"
    source_rel = f"raw/{origin}/{record['date_seen']}.md"
    extracted = extract_source_paper(repo / source_rel, arxiv_id)
    if not extracted:
        log.warning("wiki 自动沉淀跳过：未在 %s 中找到 %s", source_rel, arxiv_id)
        return False
    title, source_body = extracted

    papers, concepts = load_wiki(repo)
    concept_summaries = [
        {"slug": slug, "title": data["title"], "definition": _extract_definition(repo / "wiki/concepts" / f"{slug}.md")}
        for slug, data in concepts.items()
    ]
    paper_summaries = [
        {"id": pid, "title": data["title"], "concepts": data.get("concepts", [])}
        for pid, data in papers.items()
    ]
    payload = json.dumps(
        {
            "paper": {
                "arxiv_id": arxiv_id,
                "title": title,
                "score": record["score"],
                "source_text": source_body[:24_000],
            },
            "existing_concepts": concept_summaries,
            "existing_papers": paper_summaries,
        },
        ensure_ascii=False,
    )
    obj = llm.chat_json(PAPER_CARD_SYSTEM, payload)
    if not isinstance(obj, dict):
        raise ValueError("论文知识卡 LLM 返回非对象 JSON")

    raw_concepts = obj.get("concepts")
    if not isinstance(raw_concepts, list) or not raw_concepts:
        raise ValueError("论文知识卡缺少 concepts 列表")
    assigned: list[str] = []
    for raw_slug in raw_concepts:
        slug = str(raw_slug).strip().removeprefix("[[").removesuffix("]]")
        if not SLUG_RE.fullmatch(slug):
            raise ValueError(f"非法主题 slug：{raw_slug!r}")
        if slug not in assigned:
            assigned.append(slug)

    new_defs: dict[str, dict] = {}
    for nc in obj.get("new_concepts") or []:
        if not isinstance(nc, dict):
            continue
        slug = str(nc.get("slug") or "").strip()
        if SLUG_RE.fullmatch(slug) and slug not in concepts:
            new_defs[slug] = nc

    for slug in assigned:
        if slug not in concepts and slug not in new_defs:
            raise ValueError(f"未知主题 slug：{slug}")

    sections = obj.get("sections") if isinstance(obj.get("sections"), dict) else {}
    concept_notes = obj.get("concept_notes") if isinstance(obj.get("concept_notes"), dict) else {}

    card_text = render_paper_card(
        arxiv_id=arxiv_id,
        title=title,
        score=int(record["score"]),
        date_ingested=today,
        source_rel=source_rel,
        version=record.get("version"),
        concepts=assigned,
        sections=sections,
    )

    snapshots: dict[Path, str | None] = {}
    try:
        for slug in assigned:
            if slug in new_defs:
                nc = new_defs[slug]
                note = _clean_note(concept_notes.get(slug, ""), title)
                concept_text = render_new_concept(
                    slug=slug,
                    title=str(nc.get("title") or slug),
                    created=today,
                    definition=str(nc.get("definition") or ""),
                    understanding=list(nc.get("current_understanding") or []),
                    open_questions=list(nc.get("open_questions") or []),
                    first_paper=(arxiv_id, note),
                )
                _write_tracked(snapshots, repo / "wiki/concepts" / f"{slug}.md", concept_text)

        _write_tracked(snapshots, repo / "wiki/papers" / f"{arxiv_id}.md", card_text)

        for slug in assigned:
            if slug not in concepts:
                continue
            concept_path = repo / "wiki/concepts" / f"{slug}.md"
            existing_text = concept_path.read_text(encoding="utf-8")
            note = _clean_note(concept_notes.get(slug, ""), title)
            understanding: list[str] | None = None
            open_questions: list[str] | None = None
            try:
                merge_payload = json.dumps(
                    {
                        "concept_slug": slug,
                        "current_page": existing_text,
                        "new_paper": {"arxiv_id": arxiv_id, "title": title, "card": card_text},
                    },
                    ensure_ascii=False,
                )
                merged_obj = llm.chat_json(CONCEPT_MERGE_SYSTEM, merge_payload)
                if isinstance(merged_obj, dict):
                    cu = merged_obj.get("current_understanding")
                    oq = merged_obj.get("open_questions")
                    if isinstance(cu, list) and cu:
                        understanding = [str(x) for x in cu]
                    if isinstance(oq, list) and oq:
                        open_questions = [str(x) for x in oq]
            except (ValueError, LLMUnavailable, httpx.HTTPError):
                log.warning("主题 %s 综述融合失败，保留原综述并仅追加关键论文 %s", slug, arxiv_id)

            updated = merge_concept_page(existing_text, arxiv_id, note, understanding, open_questions)
            _write_tracked(snapshots, concept_path, updated)

        sync_wiki(repo, check=True)
        return True
    except Exception:
        _restore(snapshots)
        raise


def ingest_pending_wiki(
    repo: Path,
    topics: Topics,
    today: date | None = None,
    llm: DeepSeekClient | None = None,
) -> list[str]:
    """扫描账本中未建卡的高分/补录论文，自动生成知识卡并增量更新主题页。"""
    ledger_path = repo / "raw/arxiv/index.jsonl"
    if not ledger_path.exists():
        return []
    ledger = load_ledger(ledger_path)
    papers_dir = repo / "wiki/papers"
    pending: list[tuple[str, dict]] = []
    for key, rec in ledger.items():
        score = rec.get("score")
        if score is None:
            continue
        if score < topics.deep_dive_threshold and rec.get("origin") != "seed":
            continue
        bare_id = key.removeprefix("arxiv:")
        if (papers_dir / f"{bare_id}.md").exists():
            continue
        pending.append((bare_id, rec))

    if not pending:
        return []

    day = today or date.today()
    ingested: list[str] = []

    def _run(client: DeepSeekClient) -> None:
        if not client.key:
            log.warning("未设置 DEEPSEEK_API_KEY，跳过自动 Wiki 沉淀（待处理 %d 篇）", len(pending))
            return
        for bare_id, rec in pending:
            try:
                if _ingest_one(repo, client, bare_id, rec, day):
                    ingested.append(bare_id)
                    log.info("wiki 自动沉淀完成：%s", bare_id)
            except Exception:
                log.exception("wiki 自动沉淀失败，已回滚并留待下次重试：%s", bare_id)

    if llm is not None:
        _run(llm)
    else:
        with httpx.Client(timeout=180, headers={"User-Agent": "data-agent-workbench/0.1"}) as http:
            _run(DeepSeekClient(http))
    return ingested
