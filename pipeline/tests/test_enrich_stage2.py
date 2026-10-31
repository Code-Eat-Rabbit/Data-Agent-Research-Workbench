import httpx
import respx
from httpx import Response

from pipeline.enrich import DeepDive, deep_dive, download_pdf, extract_text, fetch_html
from pipeline.sources.base import Item


def _item():
    return Item(id="arxiv:2610.11111", source="arxiv", type="paper",
                title="Spider-Agent", authors=[], url="https://arxiv.org/abs/2610.11111",
                published_date="2026-10-30", abstract="data agent for text-to-SQL")


def test_extract_text_strips_tags_script_and_whitespace():
    html = ("<html><head><script>var x=1;</script><style>a{}</style></head>"
            "<body><h1>Title</h1><p>Method   pipeline.</p></body></html>")
    assert extract_text(html) == "Title Method pipeline."


@respx.mock
def test_fetch_html_404_returns_none():
    respx.get("https://arxiv.org/html/2610.11111").mock(return_value=Response(404))
    assert fetch_html(httpx.Client(), "2610.11111") is None


@respx.mock
def test_fetch_html_ok():
    respx.get("https://arxiv.org/html/2610.11111").mock(
        return_value=Response(200, text="<p>full text</p>"))
    assert fetch_html(httpx.Client(), "2610.11111") == "<p>full text</p>"


@respx.mock
def test_download_pdf_writes_file(tmp_path):
    respx.get("https://arxiv.org/pdf/2610.11111").mock(
        return_value=Response(200, content=b"%PDF-1.4 fake"))
    dest = tmp_path / "raw/arxiv/pdf/2026-10/2610.11111.pdf"
    assert download_pdf(httpx.Client(), "2610.11111", dest) is True
    assert dest.read_bytes().startswith(b"%PDF")


@respx.mock
def test_download_pdf_non_200_returns_false(tmp_path):
    respx.get("https://arxiv.org/pdf/2610.11111").mock(return_value=Response(403))
    dest = tmp_path / "x.pdf"
    assert download_pdf(httpx.Client(), "2610.11111", dest) is False
    assert not dest.exists()


class FakeLLM:
    def __init__(self, obj):
        self.obj = obj
        self.users = []

    def chat_json(self, system, user):
        self.users.append(user)
        return self.obj


def test_deep_dive_with_fulltext():
    llm = FakeLLM({
        "problem_definition": "问题", "method_pipeline": "管线",
        "key_techniques": ["反思", "工具调用"],
        "experiment_setup": {"datasets": "BIRD", "metrics": "EX"},
        "code_links": ["https://github.com/x/y"],
        "assumptions_and_reproduction": "假设",
        "limitations": "局限", "related_differences": "差异",
    })
    dive = deep_dive(llm, _item(), "全文内容")
    assert dive.method_pipeline == "管线"
    assert dive.key_techniques == ["反思", "工具调用"]
    assert dive.experiment_setup["datasets"] == "BIRD"
    assert dive.fulltext is True
    assert "全文内容" in llm.users[0]


def test_deep_dive_without_fulltext_marks_degraded():
    llm = FakeLLM({"problem_definition": "仅摘要", "method_pipeline": ""})
    dive = deep_dive(llm, _item(), None)
    assert dive.fulltext is False
    assert "无全文" in llm.users[0]


def test_deep_dive_llm_failure_returns_empty_dive():
    class Boom:
        def chat_json(self, system, user):
            raise ValueError("bad json twice")
    dive = deep_dive(Boom(), _item(), "全文")
    assert dive.method_pipeline == "" and dive.fulltext is True


def test_deep_dive_non_dict_llm_return_degrades():
    class ListLLM:
        def chat_json(self, system, user):
            return []
    dive = deep_dive(ListLLM(), _item(), "全文")
    assert dive.method_pipeline == "" and dive.fulltext is True
