"""种子收件箱：raw/inbox.txt → 按 id 抓取 → 完整深挖 → raw/seeds/ 存档 → 账本。

规格：docs/superpowers/specs/2026-11-01-seed-literature-inbox-design.md
- run/backfill 开头消费；成功行移出收件箱，失败行保留重试
- stage1 仅取速览/三要素，分数弃用（钦定 SEED_SCORE）
- 全文降级链：arxiv HTML → 本地 PDF + docling CLI → 仅摘要
"""

import logging
import shutil
import subprocess
import tempfile
from pathlib import Path

log = logging.getLogger(__name__)

SEED_SCORE = 9
DOCLING_TIMEOUT = 300


def _fulltext_via_docling(pdf_path: Path) -> str | None:
    """本机 docling CLI 转 PDF → markdown 文本；任何失败返回 None（降级摘要）。"""
    exe = shutil.which("docling")
    if not exe:
        return None
    with tempfile.TemporaryDirectory() as td:
        try:
            proc = subprocess.run(
                [exe, "convert", str(pdf_path), "--to", "md", "-o", td],
                capture_output=True, timeout=DOCLING_TIMEOUT)
        except (subprocess.TimeoutExpired, OSError):
            log.warning("docling 转换失败 %s", pdf_path.name, exc_info=True)
            return None
        if proc.returncode != 0:
            log.warning("docling 非零退出 %s：rc=%s", pdf_path.name, proc.returncode)
            return None
        mds = sorted(Path(td).glob("*.md"))
        if not mds:
            log.warning("docling 未产出 markdown：%s", pdf_path.name)
            return None
        return mds[0].read_text(encoding="utf-8")[:120_000]
