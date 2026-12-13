"""版本化推荐清单。未入账的 ID 在下一次运行中重试。"""

import logging
import re
from datetime import date
from pathlib import Path

import httpx
import yaml

from .runner import archive
from .sources.arxiv import fetch_by_id
from .state import load_ledger


def load_seeds(repo: Path) -> dict[str, str]:
    config = yaml.safe_load((repo / "config/seeds.yaml").read_text(encoding="utf-8"))
    if not isinstance(config, dict) or not isinstance(config.get("papers"), list):
        raise ValueError("seeds.yaml 需要 papers 列表")
    papers = {}
    for entry in config["papers"]:
        if not isinstance(entry, dict) or set(entry) != {"id", "reason"}:
            raise ValueError("推荐条目需包含 id 和 reason")
        key, reason = entry["id"], entry["reason"]
        if not isinstance(key, str) or not re.fullmatch(r"[0-9]{2}(?:0[1-9]|1[0-2])\.[0-9]{4,5}", key):
            raise ValueError(f"无效的 arXiv ID，请使用双引号包裹裸 ID：{key}")
        if key in papers or not isinstance(reason, str) or not reason.strip():
            raise ValueError(f"重复 ID 或缺少推荐理由：{key}")
        papers[key] = reason.strip()
    return papers


def process_seeds(repo, topics, today=None):
    ledger = load_ledger(repo / "raw/arxiv/index.jsonl")
    todo = [key for key in load_seeds(repo) if f"arxiv:{key}" not in ledger]
    if not todo:
        return
    with httpx.Client(timeout=180, headers={"User-Agent": "data-agent-workbench/0.1"}) as http:
        items = [it for it in fetch_by_id(http, todo) if it.id.removeprefix("arxiv:") in todo]
        missing = set(todo) - {it.id.removeprefix("arxiv:") for it in items}
        if missing:
            logging.warning("arXiv 未返回，保留重试 %s", sorted(missing))
        return archive(repo, topics, today or date.today(), http, items, seeds=True)
