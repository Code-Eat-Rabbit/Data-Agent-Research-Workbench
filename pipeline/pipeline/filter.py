"""关键词加权过滤：title+abstract 归一化后子串匹配，权重和达标者进入候选。"""

import re

from .config import Keyword
from .sources.base import Item


def normalize(text: str) -> str:
    text = text.lower().replace("-", " ").replace("_", " ")
    return re.sub(r"\s+", " ", text).strip()


def keyword_score(text: str, keywords: list[Keyword]) -> int:
    norm = normalize(text)
    return sum(kw.weight for kw in keywords if normalize(kw.term) in norm)


def select_candidates(items: list[Item], keywords: list[Keyword],
                      min_weight: int) -> list[Item]:
    return [it for it in items
            if keyword_score(f"{it.title} {it.abstract}", keywords) >= min_weight]
