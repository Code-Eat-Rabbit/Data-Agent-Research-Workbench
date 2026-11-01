"""CLI 入口：pipeline run / pipeline backfill。"""

import argparse
import logging
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from .config import load_sources, load_topics
from .runner import run_day
from .seeds import process_inbox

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

    process_inbox(REPO_ROOT, topics)

    if args.cmd == "run":
        run_day(REPO_ROOT, topics)
    else:
        if args.days is not None:
            start = date.today() - timedelta(days=args.days - 1)
        else:
            start = args.since
        d = start
        while d <= date.today():
            run_day(REPO_ROOT, topics, as_of=d)
            d += timedelta(days=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
