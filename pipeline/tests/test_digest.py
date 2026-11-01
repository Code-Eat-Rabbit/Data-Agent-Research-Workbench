from pipeline.digest import EntryView, render_digest
from pipeline.enrich import DeepDive, Stage1
from pipeline.sources.base import Item


def _v(score, dive=None, pdf=None, enhanced=True):
    it = Item(id=f"arxiv:2610.0000{score}", source="arxiv", type="paper",
              title=f"论文-{score}", authors=["张三"], url=f"https://arxiv.org/abs/x{score}",
              published_date="2026-10-31", abstract="摘要原文", version="v1")
    s1 = Stage1(score=score, tldr=f"速览{score}", problem="问题", method="方法",
                conclusion="结论", details="BIRD") if enhanced else None
    return EntryView(item=it, stage1=s1, dive=dive, pdf_path=pdf)


def test_digest_tiers_and_pending_list():
    views = [
        _v(9, dive=DeepDive(problem_definition="PD", method_pipeline="MP",
                            key_techniques=["KT"], experiment_setup={"datasets": "BIRD"},
                            code_links=["https://github.com/x/y"],
                            assumptions_and_reproduction="RP", limitations="LIM",
                            related_differences="RD", fulltext=True),
           pdf="raw/arxiv/pdf/2026-10/2610.00009.pdf"),
        _v(7),
        _v(3),
        _v(0, enhanced=False),  # 未增强
    ]
    md = render_digest("2026-10-31", views, deep_threshold=8)

    assert "# arXiv 日报 · 2026-10-31" in md
    assert "高分 1 / 中分 1 / 低分 2" in md
    # 高分区：展开 + 深挖折叠 + PDF 路径 + 待沉淀
    assert "### [9] 论文-9" in md
    assert "raw/arxiv/pdf/2026-10/2610.00009.pdf" in md
    assert "<details><summary>深挖全文</summary>" in md
    assert "方法管线**：MP" in md
    assert "datasets: BIRD" in md
    assert "## 待沉淀清单" in md
    assert "- arxiv:2610.00009 — 论文-9" in md
    # 中分区：表格 + 三要素
    assert "## 中分速览区" in md
    assert "| 7 | [论文-7](https://arxiv.org/abs/x7) | 问题 | 方法 | 结论 | BIRD |" in md
    # 低分区：折叠摘要
    assert "### [3] 论文-3" in md
    assert "### [未增强] 论文-0" in md
    assert "<details><summary>摘要原文</summary>" in md


def test_digest_note_and_empty_high():
    md = render_digest("2026-10-31", [_v(5)], deep_threshold=8,
                       note="LLM 增强失败，以下为纯关键词过滤结果（未增强）")
    assert "**注意**：LLM 增强失败" in md
    assert "（无高分篇）" in md


def test_digest_marks_no_fulltext_dive():
    views = [_v(9, dive=DeepDive(fulltext=False))]
    md = render_digest("2026-10-31", views, deep_threshold=8)
    assert "（无 HTML 全文，基于摘要）" in md


def test_digest_safe_with_malformed_dive_fields():
    dive = DeepDive(key_techniques="反思式规划", code_links=None,
                    experiment_setup=["BIRD", "Spider"], fulltext=True)
    md = render_digest("2026-10-31", [_v(9, dive=dive)], deep_threshold=8)
    assert "**关键技术**：反思式规划" in md
    assert "**代码/工件**：—" in md
    assert "**实验设置**：—" in md


def test_digest_empty_mid_shows_placeholder_not_table():
    md = render_digest("2026-10-31", [_v(9), _v(3)], deep_threshold=8)
    assert "（今日无中分篇）" in md
    assert "| 分数 |" not in md


def test_digest_mid_table_escapes_pipes_and_newlines():
    s1 = Stage1(score=7, tldr="速览", problem="问题|A", method="方法\nB",
                conclusion="结论", details="C|D")
    it = Item(id="arxiv:2610.7777", source="arxiv", type="paper",
              title="管道论文", authors=["张三"], url="https://arxiv.org/abs/x7",
              published_date="2026-10-31", abstract="摘要", version="v1")
    md = render_digest("2026-10-31", [EntryView(item=it, stage1=s1, dive=None, pdf_path=None)],
                       deep_threshold=8)
    assert r"问题\|A" in md
    assert "方法 B" in md
    assert r"C\|D" in md


def _view(score=9):
    it = Item(id="arxiv:2610.00001", source="arxiv", type="paper", title="t",
              authors=[], url="u", published_date="2026-11-01",
              abstract="a", version="v1")
    return EntryView(item=it, stage1=Stage1(score=score, tldr="x"), dive=None, pdf_path=None)


def test_render_digest_default_title_unchanged():
    md = render_digest("2026-11-01", [_view()], 8)
    assert md.startswith("# arXiv 日报 · 2026-11-01\n")


def test_render_digest_custom_title():
    md = render_digest("2026-11-01", [_view()], 8, title="# 种子库 · 2026-11-01")
    assert md.startswith("# 种子库 · 2026-11-01\n")


def test_render_digest_empty_title_omits_header():
    md = render_digest("2026-11-01", [_view()], 8, title="")
    assert not md.startswith("#")
    assert md.startswith("- 收录 1 篇")
