"""账本：raw/{source}/index.jsonl，追加式，id 唯一，重复 id 忽略（幂等）。"""

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def load_ledger(path: Path) -> dict[str, dict]:
    path = Path(path)
    if not path.exists():
        return {}
    ledger: dict[str, dict] = {}
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
            ledger[rec["id"]] = rec
        except (json.JSONDecodeError, KeyError, TypeError):
            # 坏行保留在盘上供人工修复，跳过但不阻塞批次。
            logger.warning("账本坏行已跳过（第 %d 行）", lineno)
            continue
    return ledger


def append_records(path: Path, records: list[dict]) -> list[dict]:
    """仅追加账本中不存在的新记录，返回实际写入的记录列表。"""
    path = Path(path)
    known = load_ledger(path)
    seen = set(known)
    fresh = []
    for r in records:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        fresh.append(r)
    if fresh:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            for r in fresh:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return fresh
