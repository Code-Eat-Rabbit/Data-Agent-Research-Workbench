"""配置加载：topics.yaml / sources.yaml，非法配置启动即失败（fail-fast）。"""

from dataclasses import dataclass
from pathlib import Path

import yaml


class ConfigError(Exception):
    """配置文件缺失或非法。"""


@dataclass(frozen=True)
class Keyword:
    term: str
    weight: int


@dataclass(frozen=True)
class Topics:
    categories: list[str]
    keywords: list[Keyword]
    filter_min_weight: int
    deep_dive_threshold: int
    window_days: int


@dataclass(frozen=True)
class SourcesConfig:
    enabled: list[str]


def _require(mapping: dict, key: str, ctx: str):
    if key not in mapping:
        raise ConfigError(f"{ctx}: 缺少字段 {key}")
    return mapping[key]


def _read_yaml(path: Path, filename: str) -> dict:
    try:
        return yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigError(f"{filename}: 文件不存在") from exc


def load_topics(path: Path) -> Topics:
    data = _read_yaml(path, "topics.yaml")
    if not isinstance(data, dict):
        raise ConfigError("topics.yaml: 顶层应为映射")
    ctx = "topics.yaml"
    categories = _require(data, "categories", ctx)
    if not isinstance(categories, list) or not categories or not all(isinstance(c, str) and c for c in categories):
        raise ConfigError(f"{ctx}: categories 需为非空字符串列表")
    keywords: list[Keyword] = []
    for kw in _require(data, "keywords", ctx):
        if not isinstance(kw, dict):
            raise ConfigError(f"{ctx}: 非法关键词条目 {kw!r}")
        term, w = kw.get("term"), kw.get("w")
        if not term or isinstance(w, bool) or not isinstance(w, int) or w <= 0:
            raise ConfigError(f"{ctx}: 非法关键词条目 {kw!r}")
        keywords.append(Keyword(term=term, weight=w))
    fmw = _require(data, "filter_min_weight", ctx)
    ddt = _require(data, "deep_dive_threshold", ctx)
    wd = _require(data, "window_days", ctx)
    if isinstance(fmw, bool) or not isinstance(fmw, int) or fmw < 0:
        raise ConfigError(f"{ctx}: filter_min_weight 需为 >= 0 的整数")
    if isinstance(ddt, bool) or not isinstance(ddt, int) or not 1 <= ddt <= 10:
        raise ConfigError(f"{ctx}: deep_dive_threshold 需为 1-10 的整数")
    if isinstance(wd, bool) or not isinstance(wd, int) or wd < 1:
        raise ConfigError(f"{ctx}: window_days 需为 >= 1 的整数")
    return Topics(categories, keywords, fmw, ddt, wd)


def load_sources(path: Path) -> SourcesConfig:
    data = _read_yaml(path, "sources.yaml")
    if not isinstance(data, dict) or not isinstance(data.get("sources"), dict):
        raise ConfigError("sources.yaml: 缺少 sources 映射")
    enabled = []
    for name, cfg in data["sources"].items():
        if not isinstance(cfg, dict):
            raise ConfigError(f"sources.yaml: 源 {name} 配置应为映射")
        if cfg.get("enabled"):
            enabled.append(name)
    return SourcesConfig(enabled=enabled)
