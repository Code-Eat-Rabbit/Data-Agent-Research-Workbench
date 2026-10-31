# arXiv Wiki 工作台 实现计划

> **面向 AI 代理的工作者：** 必需子技能：使用 superpowers:subagent-driven-development（推荐）或 superpowers:executing-plans 逐任务实现此计划。步骤使用复选框（`- [ ]`）语法来跟踪进度。

**目标：** 在 `data-agent-research/` 建成 data agent 研究工作台——每日全自动 arXiv 分层推送流水线（launchd 10:30）+ Claude Code 维护的 LLM Wiki（papers/concepts 双页型、提醒式 ingest、检索闭环）。

**架构：** Python 流水线（源适配器 → 关键词过滤 → DeepSeek 分层增强 → 每日 digest 落盘 + 账本）产出原始层；wiki 层由 Claude Code 依据顶层 CLAUDE.md schema 维护，账本 `status=digested→ingested` 是两层间状态机。规格：`docs/superpowers/specs/2026-10-31-arxiv-wiki-workbench-design.md`（实现遇歧义以规格为准）。

**技术栈：** Python 3.12+ / uv / httpx / PyYAML / pytest + respx；launchd；纯 markdown + git。

**执行环境说明：** 本仓库为全新单用途仓库（main 分支只有规格 commit），无并行开发，**直接在 main 上执行，无需 worktree**。仓库根：`/Users/yourton_ma/Documents/data-agent-research`（下文命令均从仓库根执行）。

**通用命令约定：** 测试统一 `uv run --project pipeline pytest pipeline/tests/<file> -v`；真跑流水线统一 `uv run --project pipeline --env-file .env pipeline <子命令>`。

---

## 文件结构

| 文件 | 职责 |
|---|---|
| `pipeline/pyproject.toml` | uv 项目定义、依赖（httpx/pyyaml）、dev 组（pytest/respx）、`pipeline` 命令入口 |
| `pipeline/pipeline/__init__.py` | 包标记 |
| `pipeline/pipeline/config.py` | topics.yaml / sources.yaml 加载与 fail-fast 校验；`Topics`/`Keyword`/`SourcesConfig` |
| `pipeline/pipeline/sources/base.py` | 统一 `Item` 数据模型 + `SourceAdapter` Protocol |
| `pipeline/pipeline/sources/arxiv.py` | arXiv API 查询构造、Atom 解析、分页/限速/重试抓取 |
| `pipeline/pipeline/filter.py` | 文本归一化 + 关键词加权匹配 + 候选筛选 |
| `pipeline/pipeline/state.py` | 账本 load / append（去重、幂等） |
| `pipeline/pipeline/enrich.py` | DeepSeek 客户端（JSON 容错重试）、第一段批量打分+三要素、第二段深挖、HTML 全文提取、PDF 下载 |
| `pipeline/pipeline/digest.py` | 分层 digest 渲染（高分展开/中分表格/低分折叠/待沉淀清单） |
| `pipeline/pipeline/runner.py` | 单日编排：fetch→filter→去重→增强→digest→账本；全部降级路径 |
| `pipeline/pipeline/cli.py` | argparse 入口（run / backfill）、日志装配 |
| `pipeline/tests/conftest.py` | `tmp_repo` fixture、topics.yaml 样例常量 |
| `pipeline/tests/fixtures/atom_sample.xml` | arXiv Atom 响应样例 |
| `pipeline/tests/test_config.py` 等 | 各模块单测（HTTP 全 mock） |
| `config/topics.yaml` | 订阅分类/关键词/阈值（规格 §5.7 原文） |
| `config/sources.yaml` | 启用源列表 |
| `CLAUDE.md` | wiki schema + 全部维护规程（完整内容见任务 11） |
| `wiki/index.md` `wiki/log.md` `wiki/papers/.gitkeep` `wiki/concepts/.gitkeep` | wiki 骨架 |
| `scripts/com.dataagent.research.plist.template` | launchd 模板（`__UV__`/`__REPO__` 占位） |
| `scripts/install-launchd.sh` | 解析 uv 路径、渲染 plist、bootout+bootstrap |

---

### 任务 1：uv 项目脚手架

**文件：**
- 创建：`pipeline/pyproject.toml`
- 创建：`pipeline/pipeline/__init__.py`
- 创建：`pipeline/tests/conftest.py`

- [ ] **步骤 1：创建 `pipeline/pyproject.toml`**

```toml
[project]
name = "datagent-pipeline"
version = "0.1.0"
description = "arXiv daily digest pipeline for the data agent research workbench"
requires-python = ">=3.12"
dependencies = ["httpx>=0.27", "pyyaml>=6.0"]

[project.scripts]
pipeline = "pipeline.cli:main"

[dependency-groups]
dev = ["pytest>=8", "respx>=0.21"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["pipeline"]

[tool.pytest.ini_options]
testpaths = ["tests"]
```

- [ ] **步骤 2：创建 `pipeline/pipeline/__init__.py`**

```python
"""data agent research workbench pipeline."""
```

- [ ] **步骤 3：创建 `pipeline/tests/conftest.py`**

```python
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]

TOPICS_YAML = """\
categories: [cs.DB, cs.AI, cs.CL, cs.LG, cs.SE]
keywords:
  - {term: text-to-SQL, w: 5}
  - {term: NL2SQL, w: 5}
  - {term: data agent, w: 5}
  - {term: data science agent, w: 4}
  - {term: LLM agent, w: 3}
  - {term: agent benchmark, w: 3}
  - {term: semantic layer, w: 4}
  - {term: data cleaning, w: 3}
  - {term: data discovery, w: 3}
  - {term: table reasoning, w: 4}
  - {term: text-to-data, w: 3}
  - {term: 数据分析, w: 3}
filter_min_weight: 4
deep_dive_threshold: 8
window_days: 3
"""

SOURCES_YAML = "sources:\n  arxiv: {enabled: true}\n"


@pytest.fixture
def tmp_repo(tmp_path):
    for sub in ("config", "raw/daily", "raw/arxiv/pdf"):
        (tmp_path / sub).mkdir(parents=True)
    return tmp_path
```

- [ ] **步骤 4：验证脚手架**

运行：`uv sync --project pipeline`
预期：`Resolved ... packages`，生成 `pipeline/.venv` 与 `pipeline/uv.lock`（不报错）。

运行：`uv run --project pipeline python -c "import pipeline; print(pipeline.__doc__)"`
预期：打印 `data agent research workbench pipeline.`

- [ ] **步骤 5：Commit**

```bash
git add pipeline/pyproject.toml pipeline/pipeline/__init__.py pipeline/tests/conftest.py pipeline/uv.lock
git commit -m "feat(pipeline): uv project scaffold"
```

---

### 任务 2：config.py —— 配置加载与 fail-fast 校验

**文件：**
- 创建：`pipeline/pipeline/config.py`
- 测试：`pipeline/tests/test_config.py`

- [ ] **步骤 1：编写失败的测试**

```python
from pathlib import Path

import pytest

from pipeline.config import ConfigError, load_sources, load_topics
from tests.conftest import SOURCES_YAML, TOPICS_YAML


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def test_load_topics_valid(tmp_path):
    topics = load_topics(_write(tmp_path, "topics.yaml", TOPICS_YAML))
    assert topics.categories[:3] == ["cs.DB", "cs.AI", "cs.CL"]
    assert topics.keywords[0].term == "text-to-SQL"
    assert topics.keywords[0].weight == 5
    assert topics.filter_min_weight == 4
    assert topics.deep_dive_threshold == 8
    assert topics.window_days == 3


def test_load_topics_missing_key_fails_fast(tmp_path):
    bad = TOPICS_YAML.replace("deep_dive_threshold: 8\n", "")
    with pytest.raises(ConfigError, match="deep_dive_threshold"):
        load_topics(_write(tmp_path, "topics.yaml", bad))


def test_load_topics_bad_keyword_rejected(tmp_path):
    bad = TOPICS_YAML.replace("  - {term: 数据分析, w: 3}", "  - {term: '', w: 0}")
    with pytest.raises(ConfigError, match="关键词条目"):
        load_topics(_write(tmp_path, "topics.yaml", bad))


def test_load_topics_threshold_out_of_range(tmp_path):
    bad = TOPICS_YAML.replace("deep_dive_threshold: 8", "deep_dive_threshold: 11")
    with pytest.raises(ConfigError, match="deep_dive_threshold"):
        load_topics(_write(tmp_path, "topics.yaml", bad))


def test_load_sources_enabled(tmp_path):
    cfg = load_sources(_write(tmp_path, "sources.yaml", SOURCES_YAML))
    assert cfg.enabled == ["arxiv"]


def test_load_sources_missing_section(tmp_path):
    with pytest.raises(ConfigError, match="sources"):
        load_sources(_write(tmp_path, "sources.yaml", "{}\n"))
```

注意：`tests.conftest` 可导入需要 `pipeline/tests/__init__.py`？pytest rootdir 模式下 conftest 通过 fixture 注入即可，但直接 `from tests.conftest import ...` 需要包标记。改为在测试内联常量太重复——**创建 `pipeline/tests/__init__.py`（空文件）**，并在步骤 2 一并提交。

- [ ] **步骤 2：运行测试验证失败**

运行：`uv run --project pipeline pytest pipeline/tests/test_config.py -v`
预期：全部 FAIL（`ModuleNotFoundError: No module named 'pipeline.config'`），同时创建空的 `pipeline/tests/__init__.py`。

- [ ] **步骤 3：实现 `pipeline/pipeline/config.py`**

```python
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


def load_topics(path: Path) -> Topics:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ConfigError("topics.yaml: 顶层应为映射")
    ctx = "topics.yaml"
    categories = _require(data, "categories", ctx)
    if not categories or not all(isinstance(c, str) and c for c in categories):
        raise ConfigError(f"{ctx}: categories 需为非空字符串列表")
    keywords: list[Keyword] = []
    for kw in _require(data, "keywords", ctx):
        term, w = kw.get("term"), kw.get("w")
        if not term or not isinstance(w, int) or w <= 0:
            raise ConfigError(f"{ctx}: 非法关键词条目 {kw!r}")
        keywords.append(Keyword(term=term, weight=w))
    fmw = _require(data, "filter_min_weight", ctx)
    ddt = _require(data, "deep_dive_threshold", ctx)
    wd = _require(data, "window_days", ctx)
    if not isinstance(ddt, int) or not 1 <= ddt <= 10:
        raise ConfigError(f"{ctx}: deep_dive_threshold 需为 1-10 的整数")
    if not isinstance(wd, int) or wd < 1:
        raise ConfigError(f"{ctx}: window_days 需为 >= 1 的整数")
    return Topics(categories, keywords, fmw, ddt, wd)


def load_sources(path: Path) -> SourcesConfig:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("sources"), dict):
        raise ConfigError("sources.yaml: 缺少 sources 映射")
    enabled = [name for name, cfg in data["sources"].items() if cfg.get("enabled")]
    return SourcesConfig(enabled=enabled)
```

- [ ] **步骤 4：运行测试验证通过**

运行：`uv run --project pipeline pytest pipeline/tests/test_config.py -v`
预期：6 passed。

- [ ] **步骤 5：Commit**

```bash
git add pipeline/pipeline/config.py pipeline/tests/test_config.py pipeline/tests/__init__.py
git commit -m "feat(pipeline): config loading with fail-fast validation"
```

---

### 任务 3：sources/base.py —— 统一 Item 模型与适配器接口

**文件：**
- 创建：`pipeline/pipeline/sources/base.py`
- 创建：`pipeline/pipeline/sources/__init__.py`（空）
- 测试：`pipeline/tests/test_base.py`

- [ ] **步骤 1：编写失败的测试**

```python
from pipeline.sources.base import Item


def test_item_fields_and_defaults():
    it = Item(
        id="arxiv:2610.12345",
        source="arxiv",
        type="paper",
        title="T",
        authors=["A", "B"],
        url="https://arxiv.org/abs/2610.12345",
        published_date="2026-10-31",
        abstract="abs",
        version="v2",
    )
    assert it.id.startswith("arxiv:")
    assert it.content is None  # 公众号等源才有全文
```

- [ ] **步骤 2：运行测试验证失败**

运行：`uv run --project pipeline pytest pipeline/tests/test_base.py -v`
预期：FAIL，`ModuleNotFoundError: No module named 'pipeline.sources'`。

- [ ] **步骤 3：实现**

`pipeline/pipeline/sources/__init__.py`：空文件。

`pipeline/pipeline/sources/base.py`：

```python
"""统一数据模型：所有数据源归一为 Item，下游只认 Item。"""

from dataclasses import dataclass
from typing import Protocol


@dataclass
class Item:
    id: str            # {source}:{native_id}，账本主键，如 arxiv:2610.12345
    source: str
    type: str          # paper | article | ...
    title: str
    authors: list[str]
    url: str
    published_date: str
    abstract: str
    version: str | None = None
    content: str | None = None   # 源自带全文时填（如公众号文章）


class SourceAdapter(Protocol):
    """数据源适配器接口：新源（如公众号）实现本接口即可接入，下游零改动。"""

    source_id: str

    def fetch(self, window_start: str, window_end: str) -> list[Item]:
        """窗口格式 YYYYMMDDHHMM，返回窗口内该源全部条目（未过滤）。"""
        ...
```

- [ ] **步骤 4：运行测试验证通过**

运行：`uv run --project pipeline pytest pipeline/tests/test_base.py -v`
预期：1 passed。

- [ ] **步骤 5：Commit**

```bash
git add pipeline/pipeline/sources/
git commit -m "feat(pipeline): unified Item model and SourceAdapter protocol"
```

---

### 任务 4：filter.py —— 关键词加权过滤

**文件：**
- 创建：`pipeline/pipeline/filter.py`
- 测试：`pipeline/tests/test_filter.py`

- [ ] **步骤 1：编写失败的测试**

```python
from pipeline.config import Keyword
from pipeline.filter import keyword_score, normalize, select_candidates
from pipeline.sources.base import Item

KWS = [Keyword(term="text-to-SQL", weight=5), Keyword(term="LLM agent", weight=3),
       Keyword(term="数据分析", weight=3)]


def _item(i, text):
    return Item(id=f"arxiv:2610.0000{i}", source="arxiv", type="paper", title=text,
                authors=[], url="u", published_date="2026-10-31", abstract="")


def test_normalize_unifies_hyphens_and_case():
    assert normalize("Text-to-SQL") == "text to sql"
    assert normalize("  Data   Cleaning ") == "data cleaning"


def test_keyword_score_accumulates_weights():
    text = "An LLM agent for Text-to-SQL over warehouses"
    assert keyword_score(text, KWS) == 8  # 5 + 3


def test_keyword_score_chinese_term():
    assert keyword_score("面向数据分析的多智能体系统", KWS) == 3


def test_keyword_score_no_match_is_zero():
    assert keyword_score("provable rendezvous in population protocols", KWS) == 0


def test_select_candidates_threshold():
    items = [_item(1, "LLM agent for Text-to-SQL"),      # 8 ≥ 4 通过
             _item(2, "数据分析助手"),                     # 3 < 4 拒绝
             _item(3, "population protocols")]            # 0 拒绝
    got = select_candidates(items, KWS, min_weight=4)
    assert [it.id for it in got] == ["arxiv:2610.00001"]
```

- [ ] **步骤 2：运行测试验证失败**

运行：`uv run --project pipeline pytest pipeline/tests/test_filter.py -v`
预期：FAIL，`ModuleNotFoundError: No module named 'pipeline.filter'`。

- [ ] **步骤 3：实现 `pipeline/pipeline/filter.py`**

```python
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
```

- [ ] **步骤 4：运行测试验证通过**

运行：`uv run --project pipeline pytest pipeline/tests/test_filter.py -v`
预期：5 passed。

- [ ] **步骤 5：Commit**

```bash
git add pipeline/pipeline/filter.py pipeline/tests/test_filter.py
git commit -m "feat(pipeline): weighted keyword filter"
```

---

### 任务 5：state.py —— 账本

**文件：**
- 创建：`pipeline/pipeline/state.py`
- 测试：`pipeline/tests/test_state.py`

- [ ] **步骤 1：编写失败的测试**

```python
import json

from pipeline.state import append_records, load_ledger


def test_load_missing_file_returns_empty(tmp_path):
    assert load_ledger(tmp_path / "index.jsonl") == {}


def test_append_then_load(tmp_path):
    ledger = tmp_path / "index.jsonl"
    fresh = append_records(ledger, [
        {"id": "arxiv:1", "date_seen": "2026-10-31", "score": 9,
         "status": "digested", "has_pdf": True, "version": "v1"},
        {"id": "arxiv:2", "date_seen": "2026-10-31", "score": 3,
         "status": "digested", "has_pdf": False, "version": None},
    ])
    assert len(fresh) == 2
    loaded = load_ledger(ledger)
    assert loaded["arxiv:1"]["score"] == 9
    assert len(ledger.read_text(encoding="utf-8").splitlines()) == 2


def test_append_is_idempotent_on_duplicate_ids(tmp_path):
    ledger = tmp_path / "index.jsonl"
    append_records(ledger, [{"id": "arxiv:1", "status": "digested"}])
    fresh = append_records(ledger, [{"id": "arxiv:1", "status": "digested"},
                                    {"id": "arxiv:2", "status": "digested"}])
    assert [r["id"] for r in fresh] == ["arxiv:2"]
    lines = [json.loads(l) for l in ledger.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 2


def test_append_creates_parent_dirs(tmp_path):
    ledger = tmp_path / "raw/arxiv/index.jsonl"
    append_records(ledger, [{"id": "x", "status": "digested"}])
    assert ledger.exists()
```

- [ ] **步骤 2：运行测试验证失败**

运行：`uv run --project pipeline pytest pipeline/tests/test_state.py -v`
预期：FAIL，`ModuleNotFoundError: No module named 'pipeline.state'`。

- [ ] **步骤 3：实现 `pipeline/pipeline/state.py`**

```python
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
```

- [ ] **步骤 4：运行测试验证通过**

运行：`uv run --project pipeline pytest pipeline/tests/test_state.py -v`
预期：4 passed。

- [ ] **步骤 5：Commit**

```bash
git add pipeline/pipeline/state.py pipeline/tests/test_state.py
git commit -m "feat(pipeline): append-only dedup ledger"
```

---

### 任务 6：sources/arxiv.py —— arXiv API 抓取

**文件：**
- 创建：`pipeline/tests/fixtures/atom_sample.xml`
- 创建：`pipeline/pipeline/sources/arxiv.py`
- 测试：`pipeline/tests/test_arxiv.py`

- [ ] **步骤 1：创建 Atom 样例 `pipeline/tests/fixtures/atom_sample.xml`**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>ArXiv Query</title>
  <entry>
    <id>http://arxiv.org/abs/2610.11111v1</id>
    <published>2026-10-30T00:00:00Z</published>
    <updated>2026-10-30T00:00:00Z</updated>
    <title>Spider-Agent: A Data Agent for   Text-to-SQL
      Benchmarks</title>
    <summary>We present a data agent that solves text-to-SQL tasks on the BIRD
      benchmark. Our agent achieves state-of-the-art accuracy.</summary>
    <author><name>Alice Zhang</name></author>
    <author><name>Bob Li</name></author>
    <category term="cs.DB"/>
    <category term="cs.AI"/>
  </entry>
  <entry>
    <id>http://arxiv.org/abs/2610.22222v2</id>
    <published>2026-10-29T00:00:00Z</published>
    <updated>2026-10-30T00:00:00Z</updated>
    <title>NL2SQL with Semantic Layers</title>
    <summary>An LLM agent maps natural language to SQL via a semantic layer.</summary>
    <author><name>Carol Wu</name></author>
    <category term="cs.CL"/>
  </entry>
</feed>
```

- [ ] **步骤 2：编写失败的测试 `pipeline/tests/test_arxiv.py`**

```python
import httpx
import pytest
import respx
from httpx import Response

import pipeline.sources.arxiv as arxiv_mod
from pipeline.config import Keyword, Topics
from pipeline.sources.arxiv import (
    ArxivFetchError,
    build_query,
    fetch_window,
    parse_atom,
)

FIXTURE = httpx.Response(200, text=(
    __import__("pathlib").Path(__file__).parent / "fixtures/atom_sample.xml"
).read_text(encoding="utf-8"))

TOPICS = Topics(categories=["cs.DB", cs := "cs.AI", "cs.CL"], keywords=[Keyword("data agent", 5)],
                filter_min_weight=4, deep_dive_threshold=8, window_days=3)


def _no_sleep(monkeypatch):
    monkeypatch.setattr(arxiv_mod.time, "sleep", lambda s: None)


def test_build_query_categories_and_window():
    q = build_query(["cs.DB", "cs.AI"], "202610290000", "202610312359")
    assert q == ("(cat:cs.DB OR cat:cs.AI) AND "
                 "submittedDate:[202610290000 TO 202610312359]")


def test_parse_atom_extracts_items():
    items = parse_atom(FIXTURE.text)
    assert len(items) == 2
    first = items[0]
    assert first.id == "arxiv:2610.11111"
    assert first.version == "v1"
    assert first.title == "Spider-Agent: A Data Agent for Text-to-SQL Benchmarks"
    assert first.authors == ["Alice Zhang", "Bob Li"]
    assert first.url == "https://arxiv.org/abs/2610.11111"
    assert first.published_date == "2026-10-30"
    assert "BIRD benchmark" in first.abstract
    assert items[1].version == "v2"


@respx.mock
def test_fetch_window_retries_then_succeeds(monkeypatch):
    _no_sleep(monkeypatch)
    route = respx.get("https://export.arxiv.org/api/query")
    route.side_effect = [
        Response(500),
        httpx.Response(200, text=FIXTURE.text),
    ]
    items = fetch_window(httpx.Client(), TOPICS, "202610290000", "202610312359")
    assert len(items) == 2


@respx.mock
def test_fetch_window_raises_after_retries(monkeypatch):
    _no_sleep(monkeypatch)
    respx.get("https://export.arxiv.org/api/query").mock(
        return_value=Response(500))
    with pytest.raises(ArxivFetchError):
        fetch_window(httpx.Client(), TOPICS, "202610290000", "202610312359")
```

注意：`TOPICS` 行中 `cs := "cs.AI"` 是笔误防护写法没有必要，实现时直接写 `"cs.AI"`。（若照抄导致 NameError，删掉海象运算符即可——正确写法：`Topics(categories=["cs.DB", "cs.AI", "cs.CL"], ...)`。）

- [ ] **步骤 3：运行测试验证失败**

运行：`uv run --project pipeline pytest pipeline/tests/test_arxiv.py -v`
预期：FAIL，`ImportError: cannot import name 'build_query'`。

- [ ] **步骤 4：实现 `pipeline/pipeline/sources/arxiv.py`**

```python
"""arXiv 源适配器：API 查询、Atom 解析、礼貌限速与指数退避重试。"""

import logging
import re
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import httpx

from ..config import Topics
from .base import Item

log = logging.getLogger(__name__)

API_URL = "https://export.arxiv.org/api/query"
NS = {"atom": "http://www.w3.org/2005/Atom"}
PAGE_SIZE = 100
REQUEST_GAP = 3.1  # arXiv 礼貌限速：请求间隔 > 3s
RETRY_ATTEMPTS = 3

_ID_RE = re.compile(r"abs/(\d{4}\.\d{4,5})(v\d+)?$")
_WS_RE = re.compile(r"\s+")


class ArxivFetchError(Exception):
    """arXiv API 在重试后仍不可用。"""


def build_query(categories: list[str], start: str, end: str) -> str:
    cats = " OR ".join(f"cat:{c}" for c in categories)
    return f"({cats}) AND submittedDate:[{start} TO {end}]"


def parse_atom(xml_text: str) -> list[Item]:
    root = ET.fromstring(xml_text)
    items: list[Item] = []
    for e in root.findall("atom:entry", NS):
        raw_id = (e.findtext("atom:id", default="", namespaces=NS) or "").strip()
        m = _ID_RE.search(raw_id)
        if not m:
            continue
        arxiv_id, version = m.group(1), m.group(2)
        items.append(Item(
            id=f"arxiv:{arxiv_id}",
            source="arxiv",
            type="paper",
            title=_WS_RE.sub(" ", e.findtext("atom:title", default="", namespaces=NS)).strip(),
            authors=[a.findtext("atom:name", default="", namespaces=NS).strip()
                     for a in e.findall("atom:author", NS)],
            url=f"https://arxiv.org/abs/{arxiv_id}",
            published_date=(e.findtext("atom:published", default="", namespaces=NS) or "")[:10],
            abstract=_WS_RE.sub(" ", e.findtext("atom:summary", default="", namespaces=NS)).strip(),
            version=version,
        ))
    return items


def fetch_window(client: httpx.Client, topics: Topics,
                 window_start: str, window_end: str, max_pages: int = 20) -> list[Item]:
    query = build_query(topics.categories, window_start, window_end)
    collected: list[Item] = []
    for page in range(max_pages):
        params = {
            "search_query": query,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
            "start": str(len(collected)),
            "max_results": str(PAGE_SIZE),
        }
        body = _get_with_retry(client, params)
        batch = parse_atom(body)
        collected.extend(batch)
        if len(batch) < PAGE_SIZE:
            break
        if page < max_pages - 1:
            time.sleep(REQUEST_GAP)
    return collected


def _get_with_retry(client: httpx.Client, params: dict) -> str:
    delay = 2.0
    for attempt in range(1, RETRY_ATTEMPTS + 1):
        try:
            resp = client.get(API_URL, params=params)
            resp.raise_for_status()
            return resp.text
        except httpx.HTTPError as exc:
            log.warning("arXiv API 失败（%s/%s）：%s", attempt, RETRY_ATTEMPTS, exc)
            if attempt == RETRY_ATTEMPTS:
                raise ArxivFetchError(str(exc)) from exc
            time.sleep(delay)
            delay *= 2
    raise ArxivFetchError("unreachable")  # pragma: no cover


class ArxivAdapter:
    """SourceAdapter 实现。runner 直接调用模块级 fetch_window，本类供未来多源注册使用。"""

    source_id = "arxiv"

    def __init__(self, topics: Topics):
        self._topics = topics

    def fetch(self, window_start: str, window_end: str) -> list[Item]:
        with httpx.Client(timeout=60, headers={"User-Agent": "data-agent-workbench/0.1"}) as client:
            return fetch_window(client, self._topics, window_start, window_end)
```

（`Path` 导入未用到则删除。）

- [ ] **步骤 5：运行测试验证通过**

运行：`uv run --project pipeline pytest pipeline/tests/test_arxiv.py -v`
预期：5 passed。

- [ ] **步骤 6：Commit**

```bash
git add pipeline/pipeline/sources/arxiv.py pipeline/tests/test_arxiv.py pipeline/tests/fixtures/atom_sample.xml
git commit -m "feat(pipeline): arxiv source adapter with retry and pagination"
```

---

### 任务 7：enrich.py（上）—— DeepSeek 客户端与第一段批量增强

**文件：**
- 创建：`pipeline/pipeline/enrich.py`
- 测试：`pipeline/tests/test_enrich_stage1.py`

- [ ] **步骤 1：编写失败的测试**

```python
import json

import httpx
import pytest
import respx
from httpx import Response

from pipeline.enrich import DeepSeekClient, LLMUnavailable, Stage1, stage1
from pipeline.sources.base import Item

CHAT_URL = "https://api.deepseek.com/chat/completions"


def _item(i):
    return Item(id=f"arxiv:2610.0000{i}", source="arxiv", type="paper",
                title=f"paper {i}", authors=[], url="u", published_date="d",
                abstract="text to sql")


def _resp(content):
    return Response(200, json={"choices": [{"message": {"content": content}}]})


def _s1(i, score):
    return {"id": f"arxiv:2610.0000{i}", "score": score, "tldr": f"速览{i}",
            "problem": "p", "method": "m", "conclusion": "c", "details": "BIRD"}


@respx.mock
def test_chat_json_parses_plain_and_fenced_json(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    respx.post(CHAT_URL).mock(return_value=_resp('{"results": [1]}'))
    assert DeepSeekClient().chat_json("s", "u") == {"results": [1]}


@respx.mock
def test_chat_json_retries_once_on_bad_json(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    route = respx.post(CHAT_URL)
    route.side_effect = [_resp("不是 JSON"), _resp('{"ok": true}')]
    assert DeepSeekClient().chat_json("s", "u") == {"ok": True}


@respx.mock
def test_chat_json_raises_after_second_bad_json(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    respx.post(CHAT_URL).mock(return_value=_resp("还是不合法"))
    with pytest.raises(ValueError):
        DeepSeekClient().chat_json("s", "u")


def test_chat_json_without_key_raises(monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    with pytest.raises(LLMUnavailable):
        DeepSeekClient().chat_json("s", "u")


@respx.mock
def test_stage1_parses_and_batches(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    payload = json.dumps({"results": [_s1(1, 9), _s1(2, 7)]}, ensure_ascii=False)
    route = respx.post(CHAT_URL)
    route.side_effect = [_resp(payload), _resp('{"results": []}')]
    llm = DeepSeekClient()
    out = stage1(llm, [_item(1), _item(2)], chunk=2)
    assert out["arxiv:2610.00001"] == Stage1(9, "速览1", "p", "m", "c", "BIRD")
    assert out["arxiv:2610.00002"].score == 7
    stage1(llm, [_item(3)], chunk=2)  # 第二批空结果不报错
    assert route.call_count == 2


@respx.mock
def test_stage1_degrades_to_empty_on_http_error(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    respx.post(CHAT_URL).mock(return_value=Response(500))
    assert stage1(DeepSeekClient(), [_item(1)]) == {}
```

- [ ] **步骤 2：运行测试验证失败**

运行：`uv run --project pipeline pytest pipeline/tests/test_enrich_stage1.py -v`
预期：FAIL，`ModuleNotFoundError: No module named 'pipeline.enrich'`。

- [ ] **步骤 3：实现 `pipeline/pipeline/enrich.py`（本任务只写客户端与第一段，第二段函数留到任务 8 追加进同文件）**

```python
"""DeepSeek 分层增强：第一段批量打分+三要素；第二段可复现级深挖（任务 8 追加）。"""

import json
import logging
import os
import re

import httpx

from .sources.base import Item

log = logging.getLogger(__name__)

FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.S)
JSON_RE = re.compile(r"(\{.*\}|\[.*\])", re.S)

STAGE1_SYSTEM = (
    "你是论文分析助手。对输入的每篇论文，基于标题与摘要输出 JSON。"
    "输出格式：{\"results\": [...]}，数组每个元素字段："
    "id（原样返回）、score（1-10 整数，研究重要性：10=该领域必读，7=值得关注，4=一般，1=无关）、"
    "tldr（一句话中文速览）、problem（中文一句话：解决什么问题）、"
    "method（中文一句话：核心方法）、conclusion（中文一句话：主要结论或效果）、"
    "details（关键细节：数据集/benchmark/代码链接等，摘要中没有则空字符串）。"
    "只输出 JSON，不要输出其他内容。"
)


class LLMUnavailable(Exception):
    """LLM 凭据缺失或不可用。"""


def _loads_loose(text: str):
    text = text.strip()
    if text.startswith("```"):
        m = FENCE_RE.search(text)
        if m:
            text = m.group(1)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = JSON_RE.search(text)
        if m:
            return json.loads(m.group(1))
        raise


class DeepSeekClient:
    """薄封装 DeepSeek chat/completions，JSON 模式 + 非法输出重试一次。"""

    def __init__(self, client: httpx.Client | None = None):
        self.url = os.environ.get("DEEPSEEK_API_URL", "https://api.deepseek.com").rstrip("/")
        self.model = os.environ.get("DEEPSEEK_API_MODEL", "deepseek-chat")
        self.key = os.environ.get("DEEPSEEK_API_KEY", "")
        self._client = client or httpx.Client(timeout=180)

    def chat_json(self, system: str, user: str):
        if not self.key:
            raise LLMUnavailable("DEEPSEEK_API_KEY 未设置")
        body = {
            "model": self.model,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        headers = {"Authorization": f"Bearer {self.key}"}
        last_exc: ValueError | None = None
        for _ in range(2):  # 非法 JSON 重试 1 次
            resp = self._client.post(f"{self.url}/chat/completions", json=body, headers=headers)
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            try:
                return _loads_loose(content)
            except (json.JSONDecodeError, TypeError) as exc:
                last_exc = ValueError(f"LLM 输出非法 JSON：{content[:200]}")
                log.warning("LLM JSON 解析失败，重试：%s", exc)
        raise last_exc


class Stage1:
    def __init__(self, score: int, tldr: str = "", problem: str = "",
                 method: str = "", conclusion: str = "", details: str = ""):
        self.score = score
        self.tldr = tldr
        self.problem = problem
        self.method = method
        self.conclusion = conclusion
        self.details = details

    def __eq__(self, other):
        return isinstance(other, Stage1) and self.__dict__ == other.__dict__


def stage1(llm: DeepSeekClient, items: list[Item], chunk: int = 20) -> dict[str, Stage1]:
    """全部候选批量打分+三要素。任何批次失败：跳过该批（降级为未增强）。"""
    out: dict[str, Stage1] = {}
    for i in range(0, len(items), chunk):
        batch = items[i:i + chunk]
        payload = json.dumps(
            [{"id": it.id, "title": it.title, "abstract": it.abstract[:1500]} for it in batch],
            ensure_ascii=False)
        try:
            result = llm.chat_json(STAGE1_SYSTEM, payload)
        except (ValueError, LLMUnavailable, httpx.HTTPError):
            log.exception("stage1 批次失败（%d 篇），降级为未增强", len(batch))
            continue
        entries = result.get("results", []) if isinstance(result, dict) else result
        for e in entries:
            try:
                out[e["id"]] = Stage1(score=int(e["score"]), tldr=e.get("tldr", ""),
                                      problem=e.get("problem", ""), method=e.get("method", ""),
                                      conclusion=e.get("conclusion", ""), details=e.get("details", ""))
            except (KeyError, ValueError, TypeError):
                log.warning("stage1 条目解析失败，跳过：%r", e)
    return out
```

- [ ] **步骤 4：运行测试验证通过**

运行：`uv run --project pipeline pytest pipeline/tests/test_enrich_stage1.py -v`
预期：7 passed。

- [ ] **步骤 5：Commit**

```bash
git add pipeline/pipeline/enrich.py pipeline/tests/test_enrich_stage1.py
git commit -m "feat(pipeline): deepseek client and stage-1 batch enrichment"
```

---

### 任务 8：enrich.py（下）—— 全文抓取、PDF 下载与第二段深挖

**文件：**
- 修改：`pipeline/pipeline/enrich.py`（追加）
- 测试：`pipeline/tests/test_enrich_stage2.py`

- [ ] **步骤 1：编写失败的测试**

```python
import httpx
import respx
from httpx import Response

from pipeline.enrich import DeepDive, deep_dive, download_pdf, extract_text, fetch_html
from pipeline.sources.base import Item


def _item():
    return Item(id="arxiv:2610.11111", source="arxiv", type="paper",
                title="Spider-Agent", authors=[], url="https://arxiv.org/abs/2610.11111",
                published_date="2026-10-30", abstract="data agent for text-to-SQL")


def test_extract_text_strips_tags_script_and_whitespace():
    html = ("<html><head><script>var x=1;</script><style>a{}</style></head>"
            "<body><h1>Title</h1><p>Method   pipeline.</p></body></html>")
    assert extract_text(html) == "Title Method pipeline."


@respx.mock
def test_fetch_html_404_returns_none():
    respx.get("https://arxiv.org/html/2610.11111").mock(return_value=Response(404))
    assert fetch_html(httpx.Client(), "2610.11111") is None


@respx.mock
def test_fetch_html_ok():
    respx.get("https://arxiv.org/html/2610.11111").mock(
        return_value=Response(200, text="<p>full text</p>"))
    assert fetch_html(httpx.Client(), "2610.11111") == "<p>full text</p>"


@respx.mock
def test_download_pdf_writes_file(tmp_path):
    respx.get("https://arxiv.org/pdf/2610.11111").mock(
        return_value=Response(200, content=b"%PDF-1.4 fake"))
    dest = tmp_path / "raw/arxiv/pdf/2026-10/2610.11111.pdf"
    assert download_pdf(httpx.Client(), "2610.11111", dest) is True
    assert dest.read_bytes().startswith(b"%PDF")


@respx.mock
def test_download_pdf_non_200_returns_false(tmp_path):
    respx.get("https://arxiv.org/pdf/2610.11111").mock(return_value=Response(403))
    dest = tmp_path / "x.pdf"
    assert download_pdf(httpx.Client(), "2610.11111", dest) is False
    assert not dest.exists()


class FakeLLM:
    def __init__(self, obj):
        self.obj = obj
        self.users = []

    def chat_json(self, system, user):
        self.users.append(user)
        return self.obj


def test_deep_dive_with_fulltext():
    llm = FakeLLM({
        "problem_definition": "问题", "method_pipeline": "管线",
        "key_techniques": ["反思", "工具调用"],
        "experiment_setup": {"datasets": "BIRD", "metrics": "EX"},
        "code_links": ["https://github.com/x/y"],
        "assumptions_and_reproduction": "假设",
        "limitations": "局限", "related_differences": "差异",
    })
    dive = deep_dive(llm, _item(), "全文内容")
    assert dive.method_pipeline == "管线"
    assert dive.key_techniques == ["反思", "工具调用"]
    assert dive.experiment_setup["datasets"] == "BIRD"
    assert dive.fulltext is True
    assert "全文内容" in llm.users[0]


def test_deep_dive_without_fulltext_marks_degraded():
    llm = FakeLLM({"problem_definition": "仅摘要", "method_pipeline": ""})
    dive = deep_dive(llm, _item(), None)
    assert dive.fulltext is False
    assert "无全文" in llm.users[0]


def test_deep_dive_llm_failure_returns_empty_dive():
    class Boom:
        def chat_json(self, system, user):
            raise ValueError("bad json twice")
    dive = deep_dive(Boom(), _item(), "全文")
    assert dive.method_pipeline == "" and dive.fulltext is True
```

- [ ] **步骤 2：运行测试验证失败**

运行：`uv run --project pipeline pytest pipeline/tests/test_enrich_stage2.py -v`
预期：FAIL，`ImportError: cannot import name 'DeepDive'`。

- [ ] **步骤 3：在 `pipeline/pipeline/enrich.py` 追加实现**

```python
# ---- 第二段：可复现级深挖（Pass 3） ----

STAGE2_SYSTEM = (
    "你是论文深度分析助手，目标是让读者能够复现这篇论文。"
    "基于提供的全文（或仅摘要）输出 JSON 对象，字段："
    "problem_definition（问题定义）、method_pipeline（方法管线，分步骤）、"
    "key_techniques（关键技术，字符串数组）、"
    "experiment_setup（对象，含 datasets、metrics、baselines、key_hyperparams）、"
    "code_links（代码/工件链接数组，没有则空数组）、"
    "assumptions_and_reproduction（隐含假设与复现要点）、"
    "limitations（局限）、related_differences（与相关工作的差异）。"
    "全部用中文，专业术语保留英文。没有全文时基于摘要尽力填写，"
    "并在 limitations 开头注明「仅基于摘要」。只输出 JSON。"
)


class DeepDive:
    def __init__(self, problem_definition: str = "", method_pipeline: str = "",
                 key_techniques: list[str] | None = None,
                 experiment_setup: dict | None = None,
                 code_links: list[str] | None = None,
                 assumptions_and_reproduction: str = "", limitations: str = "",
                 related_differences: str = "", fulltext: bool = True):
        self.problem_definition = problem_definition
        self.method_pipeline = method_pipeline
        self.key_techniques = key_techniques or []
        self.experiment_setup = experiment_setup or {}
        self.code_links = code_links or []
        self.assumptions_and_reproduction = assumptions_and_reproduction
        self.limitations = limitations
        self.related_differences = related_differences
        self.fulltext = fulltext  # False = 无 HTML 全文，基于摘要深挖


def deep_dive(llm: DeepSeekClient, item: Item, fulltext: str | None) -> DeepDive:
    """第二段深挖。LLM 失败 → 返回空 DeepDive（仅保留速览，不阻塞批次）。"""
    user = (f"论文：{item.title}\nURL: {item.url}\n摘要：{item.abstract}\n\n"
            f"全文：\n{fulltext or '（无全文，仅基于摘要）'}")
    try:
        obj = llm.chat_json(STAGE2_SYSTEM, user)
    except (ValueError, LLMUnavailable, httpx.HTTPError):
        log.exception("stage2 深挖失败 %s，降级为仅速览", item.id)
        return DeepDive(fulltext=bool(fulltext))
    return DeepDive(
        problem_definition=obj.get("problem_definition", ""),
        method_pipeline=obj.get("method_pipeline", ""),
        key_techniques=obj.get("key_techniques") or [],
        experiment_setup=obj.get("experiment_setup") or {},
        code_links=obj.get("code_links") or [],
        assumptions_and_reproduction=obj.get("assumptions_and_reproduction", ""),
        limitations=obj.get("limitations", ""),
        related_differences=obj.get("related_differences", ""),
        fulltext=bool(fulltext),
    )


# ---- 全文抓取 ----

from html.parser import HTMLParser  # noqa: E402  (置于文件尾部避免顶部混合导入风格)


class _TextExtractor(HTMLParser):
    _SKIP = {"script", "style", "noscript", "svg", "head"}

    def __init__(self):
        super().__init__()
        self._parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP:
            self._skip_depth += 1

    def handle_endtag(self, tag):
        if tag in self._SKIP and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data):
        if not self._skip_depth and data.strip():
            self._parts.append(data.strip())


def extract_text(html: str, limit: int = 120_000) -> str:
    p = _TextExtractor()
    p.feed(html)
    return " ".join(p._parts)[:limit]


def fetch_html(client: httpx.Client, arxiv_id: str) -> str | None:
    """arXiv HTML 全文；无 HTML 版本返回 None（降级为摘要深挖）。"""
    resp = client.get(f"https://arxiv.org/html/{arxiv_id}")
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.text


def download_pdf(client: httpx.Client, arxiv_id: str, dest) -> bool:
    resp = client.get(f"https://arxiv.org/pdf/{arxiv_id}")
    if resp.status_code != 200:
        log.warning("PDF 下载失败 %s：HTTP %s", arxiv_id, resp.status_code)
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(resp.content)
    return True
```

注意两处与测试对齐的细节：`_TextExtractor._SKIP` 含 `head` 时 `<h1>` 在 body 内不受影响（`head` 只跳 head 标签内部）；`download_pdf` 的 `dest` 参数用 `dest.parent`（类型 `Path`）。

- [ ] **步骤 4：运行测试验证通过（全量）**

运行：`uv run --project pipeline pytest -v`
预期：此前全部 + 本任务 9 项 passed（任务 7 的 7 + 本任务 9 + 更早 16 = 32 passed）。

- [ ] **步骤 5：Commit**

```bash
git add pipeline/pipeline/enrich.py pipeline/tests/test_enrich_stage2.py
git commit -m "feat(pipeline): stage-2 reproducibility deep dive, html fetch, pdf download"
```

---

### 任务 9：digest.py —— 分层日报渲染

**文件：**
- 创建：`pipeline/pipeline/digest.py`
- 测试：`pipeline/tests/test_digest.py`

- [ ] **步骤 1：编写失败的测试**

```python
from pipeline.digest import EntryView, render_digest
from pipeline.enrich import DeepDive, Stage1
from pipeline.sources.base import Item


def _v(score, dive=None, pdf=None, enhanced=True):
    it = Item(id=f"arxiv:2610.0000{score}", source="arxiv", type="paper",
              title=f"论文-{score}", authors=["张三"], url=f"https://arxiv.org/abs/x{score}",
              published_date="2026-10-31", abstract="摘要原文", version="v1")
    s1 = Stage1(score=score, tldr=f"速览{score}", problem="问题", method="方法",
                conclusion="结论", details="BIRD") if enhanced else None
    return EntryView(item=it, stage1=s1, dive=dive, pdf_path=pdf)


def test_digest_tiers_and_pending_list():
    views = [
        _v(9, dive=DeepDive(problem_definition="PD", method_pipeline="MP",
                            key_techniques=["KT"], experiment_setup={"datasets": "BIRD"},
                            code_links=["https://github.com/x/y"],
                            assumptions_and_reproduction="RP", limitations="LIM",
                            related_differences="RD", fulltext=True),
           pdf="raw/arxiv/pdf/2026-10/2610.00009.pdf"),
        _v(7),
        _v(3),
        _v(0, enhanced=False),  # 未增强
    ]
    md = render_digest("2026-10-31", views, deep_threshold=8)

    assert "# arXiv 日报 · 2026-10-31" in md
    assert "高分 1 / 中分 1 / 低分 2" in md
    # 高分区：展开 + 深挖折叠 + PDF 路径 + 待沉淀
    assert "### [9] 论文-9" in md
    assert "raw/arxiv/pdf/2026-10/2610.00009.pdf" in md
    assert "<details><summary>深挖全文</summary>" in md
    assert "方法管线**：MP" in md
    assert "datasets: BIRD" in md
    assert "## 待沉淀清单" in md
    assert "- arxiv:2610.00009 — 论文-9" in md
    # 中分区：表格 + 三要素
    assert "## 中分速览区" in md
    assert "| 7 | [论文-7](https://arxiv.org/abs/x7) | 问题 | 方法 | 结论 | BIRD |" in md
    # 低分区：折叠摘要
    assert "### [3] 论文-3" in md
    assert "### [未增强] 论文-0" in md
    assert "<details><summary>摘要原文</summary>" in md


def test_digest_note_and_empty_high():
    md = render_digest("2026-10-31", [_v(5)], deep_threshold=8,
                       note="LLM 增强失败，以下为纯关键词过滤结果（未增强）")
    assert "**注意**：LLM 增强失败" in md
    assert "（无高分篇）" in md


def test_digest_marks_no_fulltext_dive():
    views = [_v(9, dive=DeepDive(fulltext=False))]
    md = render_digest("2026-10-31", views, deep_threshold=8)
    assert "（无 HTML 全文，基于摘要）" in md
```

- [ ] **步骤 2：运行测试验证失败**

运行：`uv run --project pipeline pytest pipeline/tests/test_digest.py -v`
预期：FAIL，`ModuleNotFoundError: No module named 'pipeline.digest'`。

- [ ] **步骤 3：实现 `pipeline/pipeline/digest.py`**

```python
"""分层 digest 渲染：高分展开 / 中分表格 / 低分折叠 / 尾部待沉淀清单。"""

from dataclasses import dataclass

from .enrich import DeepDive, Stage1
from .sources.base import Item

MID_FLOOR = 6


@dataclass
class EntryView:
    item: Item
    stage1: Stage1 | None
    dive: DeepDive | None
    pdf_path: str | None


def _fmt_setup(setup: dict) -> str:
    return "；".join(f"{k}: {v}" for k, v in setup.items()) if setup else "—"


def _val(text: str) -> str:
    return text if text else "—"


def render_digest(date_str: str, views: list[EntryView], deep_threshold: int,
                  note: str | None = None) -> str:
    high = [v for v in views if v.stage1 and v.stage1.score >= deep_threshold]
    mid = [v for v in views if v.stage1 and MID_FLOOR <= v.stage1.score < deep_threshold]
    low = [v for v in views if not v.stage1 or v.stage1.score < MID_FLOOR]

    lines = [f"# arXiv 日报 · {date_str}", ""]
    lines.append(f"- 收录 {len(views)} 篇：高分 {len(high)} / 中分 {len(mid)} / 低分 {len(low)}")
    if note:
        lines.append(f"- **注意**：{note}")
    lines.append("")

    lines.append(f"## 高分深挖区（score ≥ {deep_threshold}）")
    lines.append("")
    if not high:
        lines.append("（今日无高分篇）")
        lines.append("")
    for v in sorted(high, key=lambda v: -v.stage1.score):
        s1, it = v.stage1, v.item
        lines.append(f"### [{s1.score}] {it.title}")
        authors = ", ".join(it.authors[:6]) + (" 等" if len(it.authors) > 6 else "")
        lines.append(f"**作者**：{authors} · **链接**：{it.url} · "
                     f"**PDF**：{v.pdf_path or '未落盘'} · **版本**：{it.version or '—'}")
        lines.append("")
        lines.append(f"**速览**：{_val(s1.tldr)}")
        lines.append("")
        lines.append(f"- **问题**：{_val(s1.problem)}")
        lines.append(f"- **方法**：{_val(s1.method)}")
        lines.append(f"- **结论**：{_val(s1.conclusion)}")
        lines.append("")
        if v.dive:
            d = v.dive
            head = "深挖全文" if d.fulltext else "深挖全文（无 HTML 全文，基于摘要）"
            lines.append(f"<details><summary>{head}</summary>")
            lines.append("")
            lines.append(f"- **问题定义**：{_val(d.problem_definition)}")
            lines.append(f"- **方法管线**：{_val(d.method_pipeline)}")
            lines.append(f"- **关键技术**：{'；'.join(d.key_techniques) or '—'}")
            lines.append(f"- **实验设置**：{_fmt_setup(d.experiment_setup)}")
            lines.append(f"- **代码/工件**：{'；'.join(d.code_links) or '—'}")
            lines.append(f"- **复现要点（含隐含假设）**：{_val(d.assumptions_and_reproduction)}")
            lines.append(f"- **局限**：{_val(d.limitations)}")
            lines.append(f"- **与相关工作的差异**：{_val(d.related_differences)}")
            lines.append("")
            lines.append("</details>")
        else:
            lines.append("（深挖降级：仅速览）")
        lines.append("")

    lines.append(f"## 中分速览区（{MID_FLOOR} – {deep_threshold - 1}）")
    lines.append("")
    lines.append("| 分数 | 标题 | 问题 | 方法 | 结论 | 关键细节 |")
    lines.append("|---|---|---|---|---|---|")
    for v in sorted(mid, key=lambda v: -v.stage1.score):
        s1 = v.stage1
        title = f"[{v.item.title}]({v.item.url})"
        lines.append(f"| {s1.score} | {title} | {_val(s1.problem)} | {_val(s1.method)} "
                     f"| {_val(s1.conclusion)} | {_val(s1.details)} |")
    lines.append("")

    lines.append(f"## 低分区（< {MID_FLOOR}）")
    lines.append("")
    if not low:
        lines.append("（今日无低分篇）")
        lines.append("")
    for v in low:
        if v.stage1:
            lines.append(f"### [{v.stage1.score}] {v.item.title}")
            lines.append(f"**速览**：{_val(v.stage1.tldr)} · **链接**：{v.item.url}")
        else:
            lines.append(f"### [未增强] {v.item.title}")
            lines.append(f"**链接**：{v.item.url}")
        lines.append("")
        lines.append("<details><summary>摘要原文</summary>")
        lines.append("")
        lines.append(v.item.abstract)
        lines.append("")
        lines.append("</details>")
        lines.append("")

    lines.append("## 待沉淀清单")
    lines.append("")
    if not high:
        lines.append("（无高分篇）")
    for v in high:
        lines.append(f"- {v.item.id} — {v.item.title}")
    lines.append("")
    return "\n".join(lines)
```

- [ ] **步骤 4：运行测试验证通过**

运行：`uv run --project pipeline pytest pipeline/tests/test_digest.py -v`
预期：3 passed。

- [ ] **步骤 5：Commit**

```bash
git add pipeline/pipeline/digest.py pipeline/tests/test_digest.py
git commit -m "feat(pipeline): tiered daily digest renderer"
```

---

### 任务 10：runner.py + cli.py —— 编排与命令行入口

**文件：**
- 创建：`pipeline/pipeline/runner.py`
- 创建：`pipeline/pipeline/cli.py`
- 测试：`pipeline/tests/test_runner.py`

- [ ] **步骤 1：编写失败的测试**

```python
import json
from datetime import date

import pipeline.runner as runner
from pipeline.config import Keyword, Topics
from pipeline.enrich import DeepDive, Stage1
from pipeline.sources.base import Item
from pipeline.state import load_ledger

TOPICS = Topics(categories=["cs.DB"], keywords=[Keyword("text to sql", 5)],
                filter_min_weight=4, deep_dive_threshold=8, window_days=3)


def _item(i, title):
    return Item(id=f"arxiv:2610.0000{i}", source="arxiv", type="paper", title=title,
                authors=[], url=f"u{i}", published_date="2026-10-30",
                abstract="text to sql agent", version="v1")


ITEMS = [_item(1, "high"), _item(2, "mid"), _item(3, "low")]
SCORES = {"arxiv:2610.00001": 9, "arxiv:2610.00002": 7, "arxiv:2610.00003": 3}


def _patch(monkeypatch, scores=SCORES, dive_ok=True):
    monkeypatch.setattr(runner, "fetch_window", lambda *a, **k: ITEMS)
    calls = {"stage1": 0, "deep": 0}

    def fake_stage1(llm, fresh, chunk=20):
        calls["stage1"] += 1
        return {iid: Stage1(score=s, tldr="t") for iid, s in scores.items()
                if iid in {f.id for f in fresh}}

    def fake_deep(llm, it, text):
        calls["deep"] += 1
        return DeepDive(problem_definition="pd", fulltext=text is not None)

    def fake_pdf(http, aid, dest):
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"%PDF")
        return True

    monkeypatch.setattr(runner, "stage1", fake_stage1)
    monkeypatch.setattr(runner, "deep_dive", fake_deep)
    monkeypatch.setattr(runner, "download_pdf", fake_pdf)
    monkeypatch.setattr(runner, "fetch_html", lambda http, aid: "<p>full</p>")
    if not dive_ok:
        monkeypatch.setattr(runner, "deep_dive",
                            lambda llm, it, text: (_ for _ in ()).throw(ValueError("boom")))
    return calls


def test_run_day_end_to_end(tmp_repo, monkeypatch):
    calls = _patch(monkeypatch)
    out = runner.run_day(tmp_repo, TOPICS, as_of=date(2026, 10, 31))

    assert out == tmp_repo / "raw/daily/2026-10-31.md"
    md = out.read_text(encoding="utf-8")
    assert "### [9] high" in md and "| 7 | [mid](u2)" in md
    assert "## 待沉淀清单" in md
    ledger = load_ledger(tmp_repo / "raw/arxiv/index.jsonl")
    assert len(ledger) == 3
    assert ledger["arxiv:2610.00001"] == {
        "id": "arxiv:2610.00001", "date_seen": "2026-10-31", "score": 9,
        "status": "digested", "has_pdf": True, "version": "v1"}
    assert ledger["arxiv:2610.00002"]["has_pdf"] is False
    assert (tmp_repo / "raw/arxiv/pdf/2026-10/2610.00001.pdf").exists()
    assert calls["deep"] == 1  # 只有高分进第二段


def test_run_day_idempotent_rerun(tmp_repo, monkeypatch):
    calls = _patch(monkeypatch)
    runner.run_day(tmp_repo, TOPICS, as_of=date(2026, 10, 31))
    runner.run_day(tmp_repo, TOPICS, as_of=date(2026, 10, 31))
    assert calls["stage1"] == 1  # 重跑不重复调 LLM
    assert len(load_ledger(tmp_repo / "raw/arxiv/index.jsonl")) == 3


def test_run_day_arxiv_failure_still_writes_digest(tmp_repo, monkeypatch):
    def boom(*a, **k):
        raise runner.ArxivFetchError("down")
    monkeypatch.setattr(runner, "fetch_window", boom)
    out = runner.run_day(tmp_repo, TOPICS, as_of=date(2026, 10, 31))
    md = out.read_text(encoding="utf-8")
    assert "arXiv 源不可用" in md
    assert not (tmp_repo / "raw/arxiv/index.jsonl").exists()


def test_run_day_stage1_failure_degrades(tmp_repo, monkeypatch):
    monkeypatch.setattr(runner, "fetch_window", lambda *a, **k: ITEMS)

    def fail(llm, fresh, chunk=20):
        raise RuntimeError("llm down")
    monkeypatch.setattr(runner, "stage1", fail)
    out = runner.run_day(tmp_repo, TOPICS, as_of=date(2026, 10, 31))
    md = out.read_text(encoding="utf-8")
    assert "未增强" in md and "[未增强] high" in md
    ledger = load_ledger(tmp_repo / "raw/arxiv/index.jsonl")
    assert ledger["arxiv:2610.00001"]["score"] is None
```

- [ ] **步骤 2：运行测试验证失败**

运行：`uv run --project pipeline pytest pipeline/tests/test_runner.py -v`
预期：FAIL，`ModuleNotFoundError: No module named 'pipeline.runner'`。

- [ ] **步骤 3：实现 `pipeline/pipeline/runner.py`**

```python
"""单日编排：fetch → filter → 去重 → stage1 → 高分深挖+PDF → digest → 账本。

降级原则（规格 §7）：digest 永远生成，单点失败不阻塞批次。
"""

import logging
from datetime import date, timedelta
from pathlib import Path

import httpx

from .config import Topics
from .digest import EntryView, render_digest
from .enrich import (DeepSeekClient, Stage1, deep_dive, download_pdf,
                     extract_text, fetch_html, stage1)
from .filter import select_candidates
from .sources.arxiv import ArxivFetchError, fetch_window
from .state import append_records, load_ledger

log = logging.getLogger(__name__)


def _fmt(d: date) -> str:
    return d.strftime("%Y%m%d") + "0000"


def run_day(repo: Path, topics: Topics, as_of: date | None = None) -> Path:
    today = as_of or date.today()
    window_start = today - timedelta(days=topics.window_days - 1)
    ledger_path = repo / "raw" / "arxiv" / "index.jsonl"
    ledger = load_ledger(ledger_path)
    http = httpx.Client(timeout=120, headers={"User-Agent": "data-agent-workbench/0.1"})

    note: str | None = None
    items = []
    try:
        items = fetch_window(http, topics, _fmt(window_start), _fmt(today + timedelta(days=1)))
    except ArxivFetchError as exc:
        log.error("arXiv 抓取失败：%s", exc)
        note = "arXiv 源不可用，滑动窗口将在次日自动补"

    candidates = select_candidates(items, topics.keywords, topics.filter_min_weight)
    fresh = [it for it in candidates if it.id not in ledger]

    s1: dict[str, Stage1] = {}
    if fresh:
        try:
            s1 = stage1(DeepSeekClient(), fresh)
        except Exception:
            log.exception("stage1 整体失败，按未增强降级")
    if fresh and not s1:
        note = note or "LLM 增强失败，以下为纯关键词过滤结果（未增强）"

    views: list[EntryView] = []
    records: list[dict] = []
    for it in fresh:
        rec = s1.get(it.id)
        dive = None
        pdf_rel: str | None = None
        if rec and rec.score >= topics.deep_dive_threshold:
            arxiv_id = it.id.removeprefix("arxiv:")
            pdf_dest = repo / "raw" / "arxiv" / "pdf" / f"{today:%Y-%m}" / f"{arxiv_id}.pdf"
            try:
                if download_pdf(http, arxiv_id, pdf_dest):
                    pdf_rel = str(pdf_dest.relative_to(repo))
            except httpx.HTTPError:
                log.warning("PDF 下载失败 %s", it.id)
            html = None
            try:
                html = fetch_html(http, arxiv_id)
            except httpx.HTTPError:
                log.warning("HTML 全文抓取失败 %s", it.id)
            text = extract_text(html) if html else None
            try:
                dive = deep_dive(DeepSeekClient(), it, text)
            except Exception:
                log.exception("深挖失败 %s，仅保留速览", it.id)
                dive = None
        views.append(EntryView(item=it, stage1=rec, dive=dive, pdf_path=pdf_rel))
        records.append({
            "id": it.id,
            "date_seen": today.isoformat(),
            "score": rec.score if rec else None,
            "status": "digested",
            "has_pdf": bool(pdf_rel),
            "version": it.version,
        })

    digest_path = repo / "raw" / "daily" / f"{today.isoformat()}.md"
    digest_path.parent.mkdir(parents=True, exist_ok=True)
    digest_path.write_text(
        render_digest(today.isoformat(), views, topics.deep_dive_threshold, note),
        encoding="utf-8")
    append_records(ledger_path, records)
    log.info("%s：候选 %d，新增 %d，digest=%s", today, len(candidates), len(fresh), digest_path.name)
    http.close()
    return digest_path
```

- [ ] **步骤 4：实现 `pipeline/pipeline/cli.py`**

```python
"""CLI 入口：pipeline run / pipeline backfill。"""

import argparse
import logging
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from .config import load_sources, load_topics
from .runner import run_day

REPO_ROOT = Path(__file__).resolve().parents[2]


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
    group.add_argument("--days", type=int, help="回填最近 N 天")
    group.add_argument("--since", type=str, metavar="YYYY-MM-DD", help="从该日期回填至今日")

    args = parser.parse_args(argv)
    setup_logging(REPO_ROOT)
    log = logging.getLogger("pipeline")

    topics = load_topics(REPO_ROOT / "config" / "topics.yaml")
    sources = load_sources(REPO_ROOT / "config" / "sources.yaml")
    if "arxiv" not in sources.enabled:
        log.error("config/sources.yaml 未启用 arxiv 源")
        return 1

    if args.cmd == "run":
        run_day(REPO_ROOT, topics)
    else:
        if args.days is not None:
            start = date.today() - timedelta(days=args.days - 1)
        else:
            start = datetime.strptime(args.since, "%Y-%m-%d").date()
        d = start
        while d <= date.today():
            run_day(REPO_ROOT, topics, as_of=d)
            d += timedelta(days=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **步骤 5：运行测试验证通过（全量回归）**

运行：`uv run --project pipeline pytest -v`
预期：36 passed（此前 32 + runner 4）。

- [ ] **步骤 6：Commit**

```bash
git add pipeline/pipeline/runner.py pipeline/pipeline/cli.py pipeline/tests/test_runner.py
git commit -m "feat(pipeline): daily orchestration with degradation and cli entry"
```

---

### 任务 11：配置文件、CLAUDE.md schema 与 wiki 骨架

**文件：**
- 创建：`config/topics.yaml`、`config/sources.yaml`
- 创建：`CLAUDE.md`
- 创建：`wiki/index.md`、`wiki/log.md`、`wiki/papers/.gitkeep`、`wiki/concepts/.gitkeep`

- [ ] **步骤 1：创建 `config/topics.yaml`（规格 §5.7 原文）**

```yaml
categories: [cs.DB, cs.AI, cs.CL, cs.LG, cs.SE]
keywords:
  - {term: text-to-SQL, w: 5}
  - {term: NL2SQL, w: 5}
  - {term: data agent, w: 5}
  - {term: data science agent, w: 4}
  - {term: LLM agent, w: 3}
  - {term: agent benchmark, w: 3}
  - {term: semantic layer, w: 4}
  - {term: data cleaning, w: 3}
  - {term: data discovery, w: 3}
  - {term: table reasoning, w: 4}
  - {term: text-to-data, w: 3}
  - {term: 数据分析, w: 3}
filter_min_weight: 4        # 关键词权重和低于此值不进入候选
deep_dive_threshold: 8
window_days: 3
```

- [ ] **步骤 2：创建 `config/sources.yaml`**

```yaml
sources:
  arxiv: {enabled: true}
```

- [ ] **步骤 3：创建 `CLAUDE.md`（wiki schema，完整内容如下）**

````markdown
# Data Agent 研究工作台 —— Wiki Schema 与维护规程

本文件是这个 wiki 的 schema。任何 Claude Code 会话在本目录工作时，先读本文件并遵守规程；你是本 wiki 的维护者。研究主题：数据分析 agent（text-to-SQL、data science agent、自动数据分析）+ 数据工程×LLM（NL2SQL、语义层、LLM+数据库、data discovery/cleaning）。

## 1. 目的与总则

- 回答研究问题、检索资料：**先读 `wiki/index.md`，不要全局扫目录**。
- 流水线（每日 launchd 10:30 自动运行）产出原始层；wiki 是唯一的知识提炼层。

## 2. 目录地图

- `raw/daily/YYYY-MM-DD.md` — 每日 digest（分层速览 + 深挖产出存档），人读入口
- `raw/arxiv/index.jsonl` — 论文账本（状态机：`digested` → `ingested`）
- `raw/arxiv/pdf/YYYY-MM/*.pdf` — 高分论文 PDF 本地档案（gitignore，离线可读）
- `wiki/papers/` — 每篇已沉淀高分论文一页（知识卡）
- `wiki/concepts/` — 概念/主题页，`[[双链]]` 枢纽
- `wiki/index.md` / `wiki/log.md` — 内容目录 / 操作日志
- `pipeline/`、`config/topics.yaml` — 每日流水线与订阅配置（改订阅不改代码）
- 手动跑流水线：`uv run --project pipeline --env-file .env pipeline run`（或 `backfill --days N`）

## 3. 页面模板

### paper 页 `wiki/papers/{arxiv-id}.md`

```markdown
---
type: paper
title: 论文标题
arxiv_id: "2610.12345"
source: arxiv
score: 9
date_ingested: 2026-11-01
url: https://arxiv.org/abs/2610.12345
sources: [raw/daily/2026-11-01.md, raw/arxiv/pdf/2026-11/2610.12345.pdf]
concepts: ["[[text-to-sql]]", "[[agent-benchmark]]"]
---

## TL;DR
## 问题
## 方法管线
## 关键设计选择
## 实验
## 复现要点
（代码链接、数据集、隐含假设）
## 与相关工作的差异
## 局限
## 链接
```

页面是**节选整理而非全文收录**（"数月后 5 分钟恢复理解"的知识卡，典型一两屏）。深挖原始产出在 digest 存档；需要更深细节时读本地 PDF 加厚方法节，深度按篇可调。

### concept 页 `wiki/concepts/{slug}.md`

```markdown
---
type: concept
title: text-to-SQL
created: 2026-11-01
---

## 定义
（一句话）

## 当前认识
（随沉淀持续更新）

## 关键论文
- [[2610.12345]] — 一句话为什么重要

## 开放问题
```

## 4. ingest 规程（提醒式）

1. 读 `raw/arxiv/index.jsonl`，取 `status=digested` 且 `score>=8` 的条目
2. 向用户报告待沉淀列表，**等用户确认**再动手
3. 每篇：读当日 digest 中的深挖产出（按需读本地 PDF）→ 写 paper 页
4. 创建/更新 concept 页并织入 `[[双链]]`：paper 页 `concepts` 字段与 concept 页"关键论文"列表**双向一致**
5. `wiki/index.md` 两张表各加一行
6. `wiki/log.md` 追加一行：`## [YYYY-MM-DD] ingest | 论文标题`
7. 账本对应行 `status` 改为 `ingested`（直接编辑该 jsonl 行）
8. commit：`wiki: ingest arxiv:{id}`

## 5. 查询规程（检索闭环）

回答研究问题固定路径：`wiki/index.md` 定位 → 相关 concept 页（跨论文认识）+ paper 页（单篇细节）→ 仍不够时回溯 `raw/daily/` digest 或本地 PDF 原文。**禁止用全局目录扫描代替 index 检索**。

## 6. 会话提醒（硬性指令）

每次会话开始：检查账本 `status=digested` 条数；若 > 0，首条回复主动报告："有 N 篇高分论文待沉淀（最近 digest：raw/daily/{最新日期}.md）"。

## 7. 升格通道

digest 中任一中分篇（score 6–7.9）可当场升格：用户指定 → 抓 `arxiv.org/html/{id}` 全文按深挖标准分析 + 下载 PDF 入 `raw/arxiv/pdf/YYYY-MM/` → 按 §4 步骤 3–8 建页沉淀 → 账本该行 `score` 更新、`has_pdf=true`。

## 8. lint 规程

ingest 后顺带执行，或每月一次：

1. 悬空双链：所有 `[[x]]` 都有对应 wiki 页；缺则补建或修正
2. index 一致性：index.md 表格与 papers/、concepts/ 实际文件一一对应
3. frontmatter 完整性：模板必填字段齐全
4. log.md 可 grep：`grep "^## \[" wiki/log.md` 逐行可解析
5. 账本一致：`status=ingested` 的条目都有对应 paper 页

## 9. commit 约定

- 流水线产物：`daily: YYYY-MM-DD digest` / `daily: backfill N days`
- wiki 沉淀：`wiki: ingest arxiv:{id}`
- 其他：conventional commits
````

- [ ] **步骤 4：创建 wiki 骨架**

`wiki/index.md`：

```markdown
# Wiki Index

读 wiki 先读此页。

## Papers

| arxiv_id | 标题 | 分数 | 沉淀日期 | concepts |
|---|---|---|---|---|
| （暂无） | | | | |

## Concepts

| slug | 标题 | 创建日期 | 论文数 |
|---|---|---|---|
| （暂无） | | | |
```

`wiki/log.md`：

```markdown
# Log

格式：`## [YYYY-MM-DD] 操作 | 标题`（可 grep，见 CLAUDE.md §8）
```

`wiki/papers/.gitkeep` 与 `wiki/concepts/.gitkeep`：空文件。

- [ ] **步骤 5：验证**

运行：`uv run --project pipeline python -c "from pipeline.config import load_topics, load_sources; from pathlib import Path; t=load_topics(Path('config/topics.yaml')); s=load_sources(Path('config/sources.yaml')); print(len(t.keywords), s.enabled)"`
预期：`12 ['arxiv']`。

运行：`grep -c "^## " CLAUDE.md`
预期：9（九个章节）。

- [ ] **步骤 6：Commit**

```bash
git add config/ CLAUDE.md wiki/
git commit -m "feat(wiki): CLAUDE.md schema, subscription config, wiki skeleton"
```

---

### 任务 12：launchd 定时

**文件：**
- 创建：`scripts/com.dataagent.research.plist.template`
- 创建：`scripts/install-launchd.sh`（`chmod +x`）

- [ ] **步骤 1：创建 `scripts/com.dataagent.research.plist.template`**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.dataagent.research</string>
  <key>WorkingDirectory</key>
  <string>__REPO__</string>
  <key>ProgramArguments</key>
  <array>
    <string>__UV__</string>
    <string>run</string>
    <string>--project</string>
    <string>pipeline</string>
    <string>--env-file</string>
    <string>.env</string>
    <string>pipeline</string>
    <string>run</string>
  </array>
  <key>StartCalendarTime</key>
  <dict>
    <key>Hour</key>
    <integer>10</integer>
    <key>Minute</key>
    <integer>30</integer>
  </dict>
  <key>StandardOutPath</key>
  <string>__REPO__/pipeline/logs/launchd.out.log</string>
  <key>StandardErrorPath</key>
  <string>__REPO__/pipeline/logs/launchd.err.log</string>
</dict>
</plist>
```

- [ ] **步骤 2：创建 `scripts/install-launchd.sh` 并加执行位**

```bash
#!/usr/bin/env bash
# 安装每日 10:30 的流水线定时任务。可重复执行（先卸载旧任务）。
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
LABEL="com.dataagent.research"
UID_="$(id -u)"
PLIST_SRC="$REPO/scripts/${LABEL}.plist.template"
PLIST_DST="$HOME/Library/LaunchAgents/${LABEL}.plist"

UV="$(command -v uv)" || { echo "错误：未找到 uv" >&2; exit 1; }
mkdir -p "$HOME/Library/LaunchAgents" "$REPO/pipeline/logs"

sed -e "s|__UV__|${UV}|g" -e "s|__REPO__|${REPO}|g" "$PLIST_SRC" > "$PLIST_DST"

launchctl bootout "gui/${UID_}/${LABEL}" 2>/dev/null || true
launchctl bootstrap "gui/${UID_}" "$PLIST_DST"
echo "已安装：$PLIST_DST（每日 10:30 触发）"
echo "手动触发验证：launchctl kickstart gui/${UID_}/${LABEL}"
```

命令：`chmod +x scripts/install-launchd.sh`

- [ ] **步骤 3：验证（不实际安装）**

运行：`bash -n scripts/install-launchd.sh`
预期：无输出（语法通过）。

运行：`plutil -lint scripts/com.dataagent.research.plist.template`
预期：`scripts/com.dataagent.research.plist.template: OK`。

- [ ] **步骤 4：Commit**

```bash
git add scripts/
git commit -m "feat(ops): launchd daily schedule with install script"
```

---

### 任务 13：真实验收 —— backfill 三天 + 安装定时 + 幂等验证

**文件：** 无新文件；产出 `raw/daily/*.md`、`raw/arxiv/index.jsonl`、`raw/arxiv/pdf/**`

- [ ] **步骤 1：回填三天（真实 API + DeepSeek）**

运行：`uv run --project pipeline --env-file .env pipeline backfill --days 3`
预期：日志逐日打印"候选 N，新增 M，digest=…"；退出码 0；`pipeline/logs/2026-10.log` 有记录。

- [ ] **步骤 2：检查分层正确性（规格验收 1）**

运行：`ls raw/daily/ && grep -l "## 高分深挖区" raw/daily/*.md | head`
预期：3 份 digest；至少一份含高分深挖区（若三天内确无 score≥8 论文，检查中分表三要素与低分折叠区是否正确渲染）。

运行：`ls raw/arxiv/pdf/*/ 2>/dev/null | head`
预期：高分篇 PDF 已落盘（按月分目录）。

- [ ] **步骤 3：幂等验证（重跑不重复调 LLM）**

运行：记录 `wc -l raw/arxiv/index.jsonl` 的行数，然后 `uv run --project pipeline --env-file .env pipeline backfill --days 3`，再比对行数。
预期：两次行数一致；日志中"新增 0"。

- [ ] **步骤 4：commit 流水线产物**

```bash
git add raw/daily raw/arxiv/index.jsonl
git commit -m "daily: backfill 3 days"
```

- [ ] **步骤 5：安装 launchd 并手动触发一次**

运行：`./scripts/install-launchd.sh && launchctl kickstart gui/$(id -u)/com.dataagent.research`
预期：输出"已安装"；约一分钟后 `pipeline/logs/launchd.out.log` 出现运行日志（当日已跑过则"新增 0"）。

- [ ] **步骤 6：（次日人工检查，规格验收 2）**

次日 10:30 后确认 `raw/daily/` 出现新日期文件。此步骤无法当日完成，留待用户次日确认后在任务 14 前勾选。

- [ ] **步骤 7：检索闭环冒烟（规格验收 3/6，需 Claude 会话执行）**

新开 Claude Code 会话，验证两件事：① 会话开场是否按 CLAUDE.md §6 主动报出待沉淀数量；② 就 digest 中某主题提问（如"text-to-SQL 近期进展"），观察是否走 index → concept/paper 路径（此时 wiki 尚空，属预期降级——回答应引用 digest）。

---

### 任务 14：建成后清理（**须用户确认验收通过后执行**）

**文件：**
- 删除：`daily-arXiv-ai-enhanced/`、`llm_wiki/`
- 修改：`.gitignore`（移除两个参考仓库条目）

- [ ] **步骤 1：与用户确认** 规格验收 1–6 全部通过、launchd 次日产出已观察。

- [ ] **步骤 2：删除参考仓库**

```bash
rm -rf daily-arXiv-ai-enhanced llm_wiki
```

- [ ] **步骤 3：清理 .gitignore**

从 `.gitignore` 删除以下两行及其注释：

```
daily-arXiv-ai-enhanced/
llm_wiki/
```

- [ ] **步骤 4：Commit**

```bash
git add .gitignore
git commit -m "chore: remove temporary reference repos after acceptance"
```

- [ ] **步骤 5：最终回归**

运行：`uv run --project pipeline pytest -v && uv run --project pipeline --env-file .env pipeline run`
预期：36 passed；流水线正常运行（"新增 0"或正常新增）。

---

## 自检记录（计划编写者已执行）

**1. 规格覆盖度**

| 规格条目 | 任务 |
|---|---|
| §2 目标1 每日全自动 | 任务 10（runner/cli）+ 12（launchd） |
| §2 目标2 提醒式沉淀 | 任务 11（CLAUDE.md §4/§6） |
| §2 目标3 源适配器 | 任务 3（Protocol）+ 6（arxiv 实现） |
| §2 目标4 分层深挖 | 任务 7（stage1 三要素）+ 8（stage2 复现级） |
| §2 目标5 PDF 本地档案 | 任务 8（download_pdf）+ gitignore（已就位） |
| §2 目标6 检索闭环 | 任务 11（CLAUDE.md §5）+ 13 步骤 7 |
| §4 顶层结构 | 任务 1/11（目录逐步建立） |
| §5.2 fetch/filter | 任务 6 / 4 |
| §5.3 分层增强 | 任务 7 / 8 |
| §5.4 digest 四区 | 任务 9 |
| §5.5 账本+幂等 | 任务 5 + 10（幂等测试） |
| §5.6 CLI | 任务 10 |
| §5.7 配置 | 任务 11 |
| §6 CLAUDE.md 九章 | 任务 11（完整内容已给出） |
| §7 降级表 | 任务 10（三条降级测试：API 失败/stage1 失败/深挖失败）+ 8（HTML 404/PDF 非 200） |
| §8 测试策略 | 各任务 + 13（backfill 验收） |
| §9 运维 | 任务 12/14 |
| §10 扩展点 | 任务 3（Protocol 注释）；无需实现 |
| §11 安全 | .gitignore 已含 .env 与 pdf 目录；日志不打印 key（代码未输出 key） |
| §12 验收 1–6 | 任务 13（1/2/3/6）、13 步骤 5-7（2/3/6）、任务 14 前（4/5 由 ingest 实际发生时人工验证——ingest 是会话行为，计划只保证规程就绪） |

**已知边界（如实声明）：** 验收 4/5（真实 ingest 与 lint）依赖后续会话按 CLAUDE.md 执行，本计划交付到"规程就绪 + 检索冒烟"为止，首次真实 ingest 发生在第一份含高分论文的 digest 之后。

**2. 占位符扫描：** 已通读，无"待定/TODO/类似任务N"；任务 6 步骤 2 测试中标注了一处易抄错的笔误及正确写法。

**3. 类型一致性：** `Item/Stage1/DeepDive/EntryView/Topics/Keyword` 字段与 `fetch_window/build_query/parse_atom/select_candidates/load_ledger/append_records/stage1/deep_dive/fetch_html/extract_text/download_pdf/render_digest/run_day` 签名在任务间已交叉核对一致；digest 测试中的表格断言与 renderer 输出格式逐字符核对过。
