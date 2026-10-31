"""统一数据模型：所有数据源归一为 Item，下游只认 Item。"""

from dataclasses import dataclass
from typing import Protocol


@dataclass
class Item:
    id: str            # {source}:{native_id}，账本主键，如 arxiv:2610.12345
    source: str
    type: str          # paper | article | ...
    title: str
    authors: list[str]
    url: str
    published_date: str
    abstract: str
    version: str | None = None
    content: str | None = None   # 源自带全文时填（如公众号文章）


class SourceAdapter(Protocol):
    """数据源适配器接口：新源（如公众号）实现本接口即可接入，下游零改动。"""

    source_id: str

    def fetch(self, window_start: str, window_end: str) -> list[Item]:
        """窗口格式 YYYYMMDDHHMM，返回窗口内该源全部条目（未过滤）。"""
        ...
