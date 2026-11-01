"""arXiv 源适配器：API 查询、Atom 解析、礼貌限速与指数退避重试。"""

import logging
import re
import time
import xml.etree.ElementTree as ET

import httpx

from ..config import Topics
from .base import Item

log = logging.getLogger(__name__)

API_URL = "https://export.arxiv.org/api/query"
NS = {"atom": "http://www.w3.org/2005/Atom"}
PAGE_SIZE = 100
REQUEST_GAP = 3.1  # arXiv 礼貌限速：请求间隔 > 3s
RETRY_ATTEMPTS = 3

_ID_RE = re.compile(r"abs/(\d{4}\.\d{4,5})(v\d+)?$")
_WS_RE = re.compile(r"\s+")


class ArxivFetchError(Exception):
    """arXiv API 在重试后仍不可用。"""


def build_query(categories: list[str], start: str, end: str) -> str:
    cats = " OR ".join(f"cat:{c}" for c in categories)
    return f"({cats}) AND submittedDate:[{start} TO {end}]"


def parse_atom(xml_text: str) -> list[Item]:
    root = ET.fromstring(xml_text)
    items: list[Item] = []
    for e in root.findall("atom:entry", NS):
        raw_id = (e.findtext("atom:id", default="", namespaces=NS) or "").strip()
        m = _ID_RE.search(raw_id)
        if not m:
            continue
        arxiv_id, version = m.group(1), m.group(2)
        items.append(Item(
            id=f"arxiv:{arxiv_id}",
            source="arxiv",
            type="paper",
            title=_WS_RE.sub(" ", e.findtext("atom:title", default="", namespaces=NS)).strip(),
            authors=[a.findtext("atom:name", default="", namespaces=NS).strip()
                     for a in e.findall("atom:author", NS)],
            url=f"https://arxiv.org/abs/{arxiv_id}",
            published_date=(e.findtext("atom:published", default="", namespaces=NS) or "")[:10],
            abstract=_WS_RE.sub(" ", e.findtext("atom:summary", default="", namespaces=NS)).strip(),
            version=version,
        ))
    return items


def fetch_window(client: httpx.Client, topics: Topics,
                 window_start: str, window_end: str, max_pages: int = 20) -> list[Item]:
    query = build_query(topics.categories, window_start, window_end)
    collected: list[Item] = []
    for page in range(max_pages):
        params = {
            "search_query": query,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
            "start": str(len(collected)),
            "max_results": str(PAGE_SIZE),
        }
        body = _get_with_retry(client, params)
        try:
            batch = parse_atom(body)
        except ET.ParseError as exc:
            log.warning("arXiv 响应 XML 畸形：%s", exc)
            raise ArxivFetchError(f"malformed atom: {exc}") from exc
        collected.extend(batch)
        if len(batch) < PAGE_SIZE:
            break
        if page < max_pages - 1:
            time.sleep(REQUEST_GAP)
    return collected


def fetch_by_id(client: httpx.Client, ids: list[str]) -> list[Item]:
    """按 arxiv id 批量抓元数据（id_list 单请求，冷启动规模不分页）。

    缺失的 id 不在返回中，由调用方对比请求列表检测。
    """
    if not ids:
        return []
    params = {"id_list": ",".join(ids), "max_results": str(len(ids))}
    body = _get_with_retry(client, params)
    try:
        return parse_atom(body)
    except ET.ParseError as exc:
        log.warning("arXiv id_list 响应 XML 畸形：%s", exc)
        raise ArxivFetchError(f"malformed atom: {exc}") from exc


def _get_with_retry(client: httpx.Client, params: dict) -> str:
    delay = 2.0
    for attempt in range(1, RETRY_ATTEMPTS + 1):
        try:
            resp = client.get(API_URL, params=params)
            resp.raise_for_status()
            return resp.text
        except httpx.HTTPError as exc:
            log.warning("arXiv API 失败（%s/%s）：%s", attempt, RETRY_ATTEMPTS, exc)
            if attempt == RETRY_ATTEMPTS:
                raise ArxivFetchError(str(exc)) from exc
            time.sleep(delay)
            delay *= 2
    raise ArxivFetchError("unreachable")  # pragma: no cover


class ArxivAdapter:
    """SourceAdapter 实现。runner 直接调用模块级 fetch_window，本类供未来多源注册使用。"""

    source_id = "arxiv"

    def __init__(self, topics: Topics):
        self._topics = topics

    def fetch(self, window_start: str, window_end: str) -> list[Item]:
        with httpx.Client(timeout=60, headers={"User-Agent": "data-agent-workbench/0.1"}) as client:
            return fetch_window(client, self._topics, window_start, window_end)
