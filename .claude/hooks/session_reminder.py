#!/usr/bin/env python3
"""SessionStart hook：账本高分待沉淀提醒。

CLAUDE.md §6 的确定性实现：会话启动时统计 raw/arxiv/index.jsonl 中
status=digested 且 score>=8 的条目，>0 时向会话注入提醒（stdout 即上下文）。
"""
import glob
import json
import os

root = os.environ.get("CLAUDE_PROJECT_DIR")
if not root:
    root = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )

ledger = os.path.join(root, "raw", "arxiv", "index.jsonl")
pending = []
if os.path.exists(ledger):
    with open(ledger) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if entry.get("status") == "digested" and entry.get("score", 0) >= 8:
                pending.append(entry.get("id", "?"))

if pending:
    dailies = sorted(glob.glob(os.path.join(root, "raw", "daily", "*.md")))
    latest = os.path.basename(dailies[-1])[:-3] if dailies else "N/A"
    print(
        f"[wiki 自动提醒] 有 {len(pending)} 篇高分论文待沉淀"
        f"（最近 digest：raw/daily/{latest}.md）。"
        "按 CLAUDE.md §4 规程向用户报告清单并等确认后再 ingest。"
        f"待沉淀：{', '.join(pending)}"
    )
