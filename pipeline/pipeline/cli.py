"""CLI 入口：采集、补录与离线维护。"""

import argparse
import logging
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import load_sources, load_topics
from .runner import run_day
from .seeds import load_seeds, process_seeds
from .wiki import sync_wiki
from .wiki_ingest import ingest_pending_wiki
from .readme import build_readme

REPO_ROOT = Path(__file__).resolve().parents[2]


def _positive_int(value: str) -> int:
    try:
        n = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"需要整数，得到 {value!r}")
    if n < 1:
        raise argparse.ArgumentTypeError("需要 >= 1")
    return n


def _iso_date(value: str) -> date:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise argparse.ArgumentTypeError("日期格式应为 YYYY-MM-DD")


def setup_logging(repo: Path) -> None:
    logs = repo / "pipeline" / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        handlers=[
            logging.FileHandler(logs / f"{date.today():%Y-%m}.log", encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pipeline",
                                     description="data agent 工作台 arXiv 流水线")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run", help="日常：滑动窗口抓取 + 全流程")
    sub.add_parser("maintain", help="处理推荐并同步知识库及首页")
    sub.add_parser("readme", help="离线同步知识库、首页及月度归档")
    sub.add_parser("check", help="校验配置和知识库")
    bf = sub.add_parser("backfill", help="回填：初始建库或补漏")
    group = bf.add_mutually_exclusive_group(required=True)
    group.add_argument("--days", type=_positive_int, help="回填最近 N 天")
    group.add_argument("--since", type=_iso_date, metavar="YYYY-MM-DD", help="从该日期回填至今日")

    args = parser.parse_args(argv)
    setup_logging(REPO_ROOT)
    log = logging.getLogger("pipeline")

    topics = load_topics(REPO_ROOT / "config" / "topics.yaml")
    sources = load_sources(REPO_ROOT / "config" / "sources.yaml")
    if "arxiv" not in sources.enabled:
        log.error("config/sources.yaml 未启用 arxiv 源")
        return 1

    load_seeds(REPO_ROOT)
    if args.cmd == "check":
        sync_wiki(REPO_ROOT, check=True)
        return 0

    today = datetime.now(ZoneInfo("Asia/Shanghai")).date()
    if args.cmd != "readme":
        try:
            process_seeds(REPO_ROOT, topics, today)
        except Exception:
            if args.cmd == "maintain":
                raise
            log.exception("补录失败，保留待重试，继续采集日报")
    if args.cmd == "run":
        run_day(REPO_ROOT, topics, as_of=today)
    elif args.cmd == "backfill":
        d = args.since or today - timedelta(days=args.days - 1)
        while d <= today:
            run_day(REPO_ROOT, topics, as_of=d)
            d += timedelta(days=1)
    if args.cmd != "readme":
        try:
            ingest_pending_wiki(REPO_ROOT, topics, today)
        except Exception:
            log.exception("自动 Wiki 沉淀失败，继续同步索引")
    sync_wiki(REPO_ROOT)
    build_readme(REPO_ROOT, topics.deep_dive_threshold)
    return 0


if __name__ == "__main__":
    sys.exit(main())
