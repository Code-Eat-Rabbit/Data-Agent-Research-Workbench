"""DeepSeek 分层增强：第一段批量打分+三要素；第二段可复现级深挖（任务 8 追加）。"""

import json
import logging
import os
import re
from html.parser import HTMLParser

import httpx

from .sources.base import Item

log = logging.getLogger(__name__)

FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.S)
JSON_RE = re.compile(r"(\{.*\}|\[.*\])", re.S)

STAGE1_SYSTEM = (
    "你是论文分析助手。对输入的每篇论文，基于标题与摘要输出 JSON。"
    "输出格式：{\"results\": [...]}，数组每个元素字段："
    "id（原样返回）、score（1-10 整数，研究重要性：10=该领域必读，7=值得关注，4=一般，1=无关）、"
    "tldr（一句话中文速览）、problem（中文一句话：解决什么问题）、"
    "method（中文一句话：核心方法）、conclusion（中文一句话：主要结论或效果）、"
    "details（关键细节：数据集/benchmark/代码链接等，摘要中没有则空字符串）。"
    "只输出 JSON，不要输出其他内容。"
)


class LLMUnavailable(Exception):
    """LLM 凭据缺失或不可用。"""


def _loads_loose(text: str):
    text = text.strip()
    if text.startswith("```"):
        m = FENCE_RE.search(text)
        if m:
            text = m.group(1)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = JSON_RE.search(text)
        if m:
            return json.loads(m.group(1))
        raise


class DeepSeekClient:
    """薄封装 DeepSeek chat/completions，JSON 模式 + 非法输出重试一次。"""

    def __init__(self, client: httpx.Client | None = None):
        self.url = os.environ.get("DEEPSEEK_API_URL", "https://api.deepseek.com").rstrip("/")
        self.model = os.environ.get("DEEPSEEK_API_MODEL", "deepseek-chat")
        self.key = os.environ.get("DEEPSEEK_API_KEY", "")
        self._client = client or httpx.Client(timeout=180)

    def chat_json(self, system: str, user: str):
        if not self.key:
            raise LLMUnavailable("DEEPSEEK_API_KEY 未设置")
        body = {
            "model": self.model,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        headers = {"Authorization": f"Bearer {self.key}"}
        last_exc: ValueError | None = None
        for _ in range(2):  # 非法 JSON 重试 1 次
            resp = self._client.post(f"{self.url}/chat/completions", json=body, headers=headers)
            resp.raise_for_status()
            try:
                content = resp.json()["choices"][0]["message"]["content"]
            except (ValueError, KeyError, IndexError, TypeError) as exc:
                raise ValueError(f"LLM 响应形状异常：{exc}") from exc
            if not isinstance(content, str):
                raise ValueError(f"LLM 响应 content 非字符串：{content!r}")
            try:
                return _loads_loose(content)
            except (json.JSONDecodeError, TypeError) as exc:
                last_exc = ValueError(f"LLM 输出非法 JSON：{content[:200]}")
                log.warning("LLM JSON 解析失败，重试：%s", exc)
        raise last_exc


class Stage1:
    def __init__(self, score: int, tldr: str = "", problem: str = "",
                 method: str = "", conclusion: str = "", details: str = ""):
        self.score = score
        self.tldr = tldr
        self.problem = problem
        self.method = method
        self.conclusion = conclusion
        self.details = details

    def __eq__(self, other):
        return isinstance(other, Stage1) and self.__dict__ == other.__dict__


def stage1(llm: DeepSeekClient, items: list[Item], chunk: int = 20) -> dict[str, Stage1]:
    """全部候选批量打分+三要素。任何批次失败：跳过该批（降级为未增强）。"""
    out: dict[str, Stage1] = {}
    for i in range(0, len(items), chunk):
        batch = items[i:i + chunk]
        payload = json.dumps(
            [{"id": it.id, "title": it.title, "abstract": it.abstract[:1500]} for it in batch],
            ensure_ascii=False)
        try:
            result = llm.chat_json(STAGE1_SYSTEM, payload)
        except (ValueError, LLMUnavailable, httpx.HTTPError):
            log.exception("stage1 批次失败（%d 篇），降级为未增强", len(batch))
            continue
        if isinstance(result, dict):
            entries = result.get("results") or []
        elif isinstance(result, list):
            entries = result
        else:
            entries = []
        if not isinstance(entries, list):  # {"results": 3} 等真值非列表 → 整批视为空
            entries = []
        for e in entries:
            try:
                out[e["id"]] = Stage1(score=int(e["score"]), tldr=e.get("tldr", ""),
                                      problem=e.get("problem", ""), method=e.get("method", ""),
                                      conclusion=e.get("conclusion", ""), details=e.get("details", ""))
            except (KeyError, ValueError, TypeError):
                log.warning("stage1 条目解析失败，跳过：%r", e)
    return out


# ---- 第二段：可复现级深挖（Pass 3） ----

STAGE2_SYSTEM = (
    "你是论文深度分析助手，目标是让读者能够复现这篇论文。"
    "基于提供的全文（或仅摘要）输出 JSON 对象，字段："
    "problem_definition（问题定义）、method_pipeline（方法管线，分步骤）、"
    "key_techniques（关键技术，字符串数组）、"
    "experiment_setup（对象，含 datasets、metrics、baselines、key_hyperparams）、"
    "code_links（代码/工件链接数组，没有则空数组）、"
    "assumptions_and_reproduction（隐含假设与复现要点）、"
    "limitations（局限）、related_differences（与相关工作的差异）。"
    "全部用中文，专业术语保留英文。没有全文时基于摘要尽力填写，"
    "并在 limitations 开头注明「仅基于摘要」。只输出 JSON。"
)


class DeepDive:
    def __init__(self, problem_definition: str = "", method_pipeline: str = "",
                 key_techniques: list[str] | None = None,
                 experiment_setup: dict | None = None,
                 code_links: list[str] | None = None,
                 assumptions_and_reproduction: str = "", limitations: str = "",
                 related_differences: str = "", fulltext: bool = True):
        self.problem_definition = problem_definition
        self.method_pipeline = method_pipeline
        self.key_techniques = key_techniques or []
        self.experiment_setup = experiment_setup or {}
        self.code_links = code_links or []
        self.assumptions_and_reproduction = assumptions_and_reproduction
        self.limitations = limitations
        self.related_differences = related_differences
        self.fulltext = fulltext  # False = 无 HTML 全文，基于摘要深挖


def deep_dive(llm: DeepSeekClient, item: Item, fulltext: str | None) -> DeepDive:
    """第二段深挖。LLM 失败 → 返回空 DeepDive（仅保留速览，不阻塞批次）。"""
    user = (f"论文：{item.title}\nURL: {item.url}\n摘要：{item.abstract}\n\n"
            f"全文：\n{fulltext or '（无全文，仅基于摘要）'}")
    try:
        obj = llm.chat_json(STAGE2_SYSTEM, user)
    except (ValueError, LLMUnavailable, httpx.HTTPError):
        log.exception("stage2 深挖失败 %s，降级为仅速览", item.id)
        return DeepDive(fulltext=bool(fulltext))
    if not isinstance(obj, dict):
        log.warning("stage2 返回非对象 JSON，降级为空深挖 %s", item.id)
        return DeepDive(fulltext=bool(fulltext))
    return DeepDive(
        problem_definition=obj.get("problem_definition", ""),
        method_pipeline=obj.get("method_pipeline", ""),
        key_techniques=obj.get("key_techniques") or [],
        experiment_setup=obj.get("experiment_setup") or {},
        code_links=obj.get("code_links") or [],
        assumptions_and_reproduction=obj.get("assumptions_and_reproduction", ""),
        limitations=obj.get("limitations", ""),
        related_differences=obj.get("related_differences", ""),
        fulltext=bool(fulltext),
    )


# ---- 全文抓取 ----


class _TextExtractor(HTMLParser):
    _SKIP = {"script", "style", "noscript", "svg", "head"}

    def __init__(self):
        super().__init__()
        self._parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP:
            self._skip_depth += 1

    def handle_endtag(self, tag):
        if tag in self._SKIP and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data):
        if not self._skip_depth and data.strip():
            self._parts.append(" ".join(data.split()))


def extract_text(html: str, limit: int = 120_000) -> str:
    p = _TextExtractor()
    p.feed(html)
    return " ".join(p._parts)[:limit]


def fetch_html(client: httpx.Client, arxiv_id: str) -> str | None:
    """arXiv HTML 全文；无 HTML 版本返回 None（降级为摘要深挖）。"""
    resp = client.get(f"https://arxiv.org/html/{arxiv_id}")
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.text


def download_pdf(client: httpx.Client, arxiv_id: str, dest) -> bool:
    resp = client.get(f"https://arxiv.org/pdf/{arxiv_id}")
    if resp.status_code != 200:
        log.warning("PDF 下载失败 %s：HTTP %s", arxiv_id, resp.status_code)
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(resp.content)
    return True
