"""账本：raw/{source}/index.jsonl，追加式，id 唯一，重复 id 忽略（幂等）。"""

import json
from pathlib import Path


def load_ledger(path: Path) -> dict[str, dict]:
    path = Path(path)
    if not path.exists():
        return {}
    ledger: dict[str, dict] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        ledger[rec["id"]] = rec
    return ledger


def append_records(path: Path, records: list[dict]) -> list[dict]:
    """仅追加账本中不存在的新记录，返回实际写入的记录列表。"""
    path = Path(path)
    known = load_ledger(path)
    fresh = [r for r in records if r["id"] not in known]
    if fresh:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            for r in fresh:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return fresh
