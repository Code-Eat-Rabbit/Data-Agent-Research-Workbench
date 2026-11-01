"""收件箱 raw/inbox.txt：一行一条 arxiv 链接/id，宽容解析，消费后写回残余行。"""

import logging
import os
import re
from pathlib import Path

log = logging.getLogger(__name__)

_ARXIV_LINE_RE = re.compile(
    r"(?:arxiv\.org/(?:abs|pdf|html)/)?(\d{4}\.\d{4,5})(?:v\d+)?", re.IGNORECASE)


def parse_inbox(text: str) -> tuple[list[str], list[str]]:
    """→ (去重保序的 arxiv id 列表, 保留行列表)。

    空行忽略；# 注释行与无法解析的行原样进入保留行，绝不静默丢弃。
    """
    ids: list[str] = []
    seen: set[str] = set()
    keep: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            keep.append(line)
            continue
        m = _ARXIV_LINE_RE.search(line)
        if m:
            aid = m.group(1)
            if aid not in seen:
                seen.add(aid)
                ids.append(aid)
        else:
            keep.append(line)
    return ids, keep


def read_inbox(path: Path) -> str:
    path = Path(path)
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def write_inbox(path: Path, keep_lines: list[str], failed_ids: list[str]) -> None:
    """写回收件箱：注释/垃圾行原样保留，失败 id 以裸 id 行保留待重试。原子写。"""
    path = Path(path)
    content = "\n".join(keep_lines + failed_ids)
    if content:
        content += "\n"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)
