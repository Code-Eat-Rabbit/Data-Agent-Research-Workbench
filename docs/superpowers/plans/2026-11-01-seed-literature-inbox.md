# 种子文献收件箱 实现计划

> **面向 AI 代理的工作者：** 必需子技能：使用 superpowers:subagent-driven-development（推荐）或 superpowers:executing-plans 逐任务实现此计划。步骤使用复选框（`- [ ]`）语法来跟踪进度。

**目标：** 为 arxiv 每日流水线增加事件驱动的种子收件箱——向 `raw/inbox.txt` 丢 arxiv 链接即自动完整深挖入库（冷启动 + 随时补种）。

**架构：** `pipeline run`/`backfill` 开头调用 `process_inbox()`：宽容解析收件箱 → `fetch_by_id` 抓元数据 → stage1 取三要素（分数弃用、钦定 9）→ 全文三级降级（arxiv HTML → 本地 PDF + 本机 docling CLI → 仅摘要）→ 追加写入 `raw/seeds/YYYY-MM-DD.md` → 账本登记（`score=9, origin=seed`）→ 成功行移出收件箱、失败行保留重试。后续沉淀零改动走既有 §6 提醒与 §4 ingest。

**技术栈：** Python 3.12 + uv（依赖仅 httpx/pyyaml，**不新增**）；docling 通过 subprocess 复用本机安装（v2.107.0，`shutil.which("docling")` 探测）；测试 pytest + respx + monkeypatch。

**规格：** `docs/superpowers/specs/2026-11-01-seed-literature-inbox-design.md`（本计划的唯一真相源，含错误处理表 §5 与验收标准 §9）。

**范围说明：** 规格 §4.7"清单梳理流程"是会话层工作（Claude + 用户确认），不在本计划内；冷启动实跑在实现完成后由主会话执行。本计划按项目既有惯例直接在主仓库 main 上执行（与 2026-10-31 计划一致），无需 worktree。

**工作目录约定：** 所有 `pytest` 命令在 `pipeline/` 目录下执行（或用 `uv run --project pipeline pytest ...`；以下简写 `pytest`，实际命令为 `uv run --project pipeline pytest tests/... -v`，首次运行无需 `--env-file`，测试不触网）。

---

## 文件结构

| 文件 | 动作 | 职责 |
|---|---|---|
| `pipeline/pipeline/inbox.py` | 创建 | 收件箱解析/读/写回（一行一条，宽容正则，垃圾行不丢） |
| `pipeline/pipeline/seeds.py` | 创建 | `process_inbox` 编排 + `_fulltext_via_docling`（subprocess） |
| `pipeline/pipeline/sources/arxiv.py` | 修改 | 新增 `fetch_by_id`（id_list 单请求，复用 `_get_with_retry`/`parse_atom`） |
| `pipeline/pipeline/digest.py` | 修改 | `render_digest` 加可选 `title` 参数（默认行为逐字节不变） |
| `pipeline/pipeline/cli.py` | 修改 | run/backfill 分支前调 `process_inbox` |
| `.gitignore` | 修改 | 加 `raw/inbox.txt` |
| `CLAUDE.md` | 修改 | §2 目录地图两行 + 新增 §8 种子收件箱节（原 §8/§9 顺延为 §9/§10） |
| `pipeline/tests/test_inbox.py` | 创建 | 收件箱解析/写回测试 |
| `pipeline/tests/test_seeds.py` | 创建 | process_inbox 全部场景测试 |
| `pipeline/tests/test_cli.py` | 创建 | CLI 接线顺序测试 |
| `pipeline/tests/test_arxiv.py` | 修改 | 追加 fetch_by_id 用例 |
| `pipeline/tests/test_digest.py` | 修改 | 追加 title 参数用例 |

复用的现有构件（勿改动）：`stage1`/`deep_dive`/`fetch_html`/`download_pdf`/`extract_text`（enrich.py）、`EntryView`/`render_digest`（digest.py）、`load_ledger`/`append_records`（state.py）、`_get_with_retry`/`parse_atom`（arxiv.py）、`tmp_repo` fixture（conftest.py）。

---

### 任务 1：收件箱解析与写回（`inbox.py`）

**文件：**
- 创建：`pipeline/pipeline/inbox.py`
- 测试：`pipeline/tests/test_inbox.py`

- [ ] **步骤 1：编写失败的测试**

创建 `pipeline/tests/test_inbox.py`：

```python
from pipeline.inbox import parse_inbox, read_inbox, write_inbox


def test_parse_inbox_accepts_urls_bare_ids_and_versions():
    text = (
        "# 核心文献\n"
        "\n"
        "https://arxiv.org/abs/2305.03111\n"
        "https://arxiv.org/pdf/2404.02333v2\n"
        "arxiv.org/html/2212.10559\n"
        "2308.15363\n"
        "2501.12345v3\n"
    )
    ids, keep = parse_inbox(text)
    assert ids == ["2305.03111", "2404.02333", "2212.10559", "2308.15363", "2501.12345"]
    assert keep == ["# 核心文献"]  # 注释行保留，空行丢弃


def test_parse_inbox_dedups_and_keeps_garbage():
    text = (
        "2305.03111\n"
        "https://arxiv.org/abs/2305.03111v1\n"
        "not a paper at all\n"
        "https://example.com/blog/post\n"
        "# 备注：稍后核对\n"
    )
    ids, keep = parse_inbox(text)
    assert ids == ["2305.03111"]
    assert keep == ["not a paper at all", "https://example.com/blog/post", "# 备注：稍后核对"]


def test_read_inbox_missing_returns_empty(tmp_path):
    assert read_inbox(tmp_path / "raw" / "inbox.txt") == ""


def test_write_inbox_keeps_comments_garbage_and_failed_ids(tmp_path):
    path = tmp_path / "raw" / "inbox.txt"
    path.parent.mkdir(parents=True)
    write_inbox(path, ["not a paper at all", "# 备注"], ["2305.03111", "2404.02333"])
    assert path.read_text(encoding="utf-8") == (
        "not a paper at all\n# 备注\n2305.03111\n2404.02333\n")
    assert not (tmp_path / "raw" / "inbox.txt.tmp").exists()  # 原子写不留残迹


def test_write_inbox_empty_writes_empty_file(tmp_path):
    path = tmp_path / "raw" / "inbox.txt"
    path.parent.mkdir(parents=True)
    path.write_text("2305.03111\n", encoding="utf-8")
    write_inbox(path, [], [])
    assert path.read_text(encoding="utf-8") == ""
```

- [ ] **步骤 2：运行测试验证失败**

运行：`uv run --project pipeline pytest tests/test_inbox.py -v`（在 `pipeline/` 目录或仓库根均可，以下同）
预期：FAIL/ERROR，`ModuleNotFoundError: No module named 'pipeline.inbox'`

- [ ] **步骤 3：编写实现**

创建 `pipeline/pipeline/inbox.py`：

```python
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
```

- [ ] **步骤 4：运行测试验证通过**

运行：`uv run --project pipeline pytest tests/test_inbox.py -v`
预期：5 passed

- [ ] **步骤 5：Commit**

```bash
git add pipeline/pipeline/inbox.py pipeline/tests/test_inbox.py
git commit -m "feat: add seed inbox parsing and lifecycle"
```

---

### 任务 2：`fetch_by_id`（arxiv API id_list 查询）

**文件：**
- 修改：`pipeline/pipeline/sources/arxiv.py`（在 `fetch_window` 之后、`_get_with_retry` 之前追加函数）
- 测试：`pipeline/tests/test_arxiv.py`（文件末尾追加；复用现有 `FIXTURE` 与 `_no_sleep`）

- [ ] **步骤 1：编写失败的测试**

在 `pipeline/tests/test_arxiv.py` 末尾追加（import 区追加两行）：

```python
from urllib.parse import unquote

from pipeline.sources.arxiv import fetch_by_id  # 并入现有 from pipeline.sources.arxiv import 行亦可


@respx.mock
def test_fetch_by_id_queries_id_list(monkeypatch):
    _no_sleep(monkeypatch)
    route = respx.get("https://export.arxiv.org/api/query")
    route.mock(return_value=Response(200, text=FIXTURE.text))
    items = fetch_by_id(httpx.Client(), ["2610.11111", "2610.22222"])
    assert len(items) == 2
    assert items[0].id == "arxiv:2610.11111"
    url = unquote(str(route.calls.last.request.url))  # httpx 会把逗号编码为 %2C
    assert "id_list=2610.11111,2610.22222" in url
    assert "max_results=2" in url


@respx.mock
def test_fetch_by_id_empty_ids_no_request(monkeypatch):
    _no_sleep(monkeypatch)
    route = respx.get("https://export.arxiv.org/api/query").mock()
    assert fetch_by_id(httpx.Client(), []) == []
    assert not route.called


@respx.mock
def test_fetch_by_id_malformed_raises(monkeypatch):
    _no_sleep(monkeypatch)
    respx.get("https://export.arxiv.org/api/query").mock(
        return_value=Response(200, text="<feed>truncated"))
    with pytest.raises(ArxivFetchError):
        fetch_by_id(httpx.Client(), ["2610.11111"])
```

- [ ] **步骤 2：运行测试验证失败**

运行：`uv run --project pipeline pytest tests/test_arxiv.py -v`
预期：新增 3 个用例 FAIL，`ImportError: cannot import name 'fetch_by_id'`；原有 5 个用例 PASS

- [ ] **步骤 3：编写实现**

在 `pipeline/pipeline/sources/arxiv.py` 的 `fetch_window` 函数之后追加：

```python
def fetch_by_id(client: httpx.Client, ids: list[str]) -> list[Item]:
    """按 arxiv id 批量抓元数据（id_list 单请求，冷启动规模不分页）。

    缺失的 id 不在返回中，由调用方对比请求列表检测。
    """
    if not ids:
        return []
    params = {"id_list": ",".join(ids), "max_results": str(len(ids))}
    body = _get_with_retry(client, params)
    try:
        return parse_atom(body)
    except ET.ParseError as exc:
        log.warning("arXiv id_list 响应 XML 畸形：%s", exc)
        raise ArxivFetchError(f"malformed atom: {exc}") from exc
```

- [ ] **步骤 4：运行测试验证通过**

运行：`uv run --project pipeline pytest tests/test_arxiv.py -v`
预期：8 passed

- [ ] **步骤 5：Commit**

```bash
git add pipeline/pipeline/sources/arxiv.py pipeline/tests/test_arxiv.py
git commit -m "feat: add arxiv fetch_by_id for seed metadata"
```

---

### 任务 3：`render_digest` 标题参数

**文件：**
- 修改：`pipeline/pipeline/digest.py:44-54`（`render_digest` 签名与标题行）
- 测试：`pipeline/tests/test_digest.py`（末尾追加）

- [ ] **步骤 1：编写失败的测试**

在 `pipeline/tests/test_digest.py` 末尾追加（该文件已导入 `EntryView`/`render_digest`/`Stage1`/`Item`，无需新增 import；注意不要与现有 helper `_v` 重名，以下用 `_view`）：

```python
def _view(score=9):
    it = Item(id="arxiv:2610.00001", source="arxiv", type="paper", title="t",
              authors=[], url="u", published_date="2026-11-01",
              abstract="a", version="v1")
    return EntryView(item=it, stage1=Stage1(score=score, tldr="x"), dive=None, pdf_path=None)


def test_render_digest_default_title_unchanged():
    md = render_digest("2026-11-01", [_view()], 8)
    assert md.startswith("# arXiv 日报 · 2026-11-01\n")


def test_render_digest_custom_title():
    md = render_digest("2026-11-01", [_view()], 8, title="# 种子库 · 2026-11-01")
    assert md.startswith("# 种子库 · 2026-11-01\n")


def test_render_digest_empty_title_omits_header():
    md = render_digest("2026-11-01", [_view()], 8, title="")
    assert not md.startswith("#")
    assert md.startswith("- 收录 1 篇")
```

- [ ] **步骤 2：运行测试验证失败**

运行：`uv run --project pipeline pytest tests/test_digest.py -v`
预期：新增 3 个 FAIL（`TypeError: render_digest() got an unexpected keyword argument 'title'`），原有用例 PASS

- [ ] **步骤 3：编写实现**

修改 `pipeline/pipeline/digest.py` 的 `render_digest`（原 44-54 行区域）：

```python
def render_digest(date_str: str, views: list[EntryView], deep_threshold: int,
                  note: str | None = None, title: str | None = None) -> str:
    """title：None=默认日报标题；具体字符串=自定义标题；""=省略标题行（追加批次用）。"""
    high = [v for v in views if v.stage1 and v.stage1.score >= deep_threshold]
    mid = [v for v in views if v.stage1 and MID_FLOOR <= v.stage1.score < deep_threshold]
    low = [v for v in views if not v.stage1 or v.stage1.score < MID_FLOOR]

    if title is None:
        title = f"# arXiv 日报 · {date_str}"
    lines: list[str] = []
    if title:
        lines += [title, ""]
```

（`lines` 之后的收录统计行起保持原样，即原第 51 行起的两行 `lines.append(...)` 不变。）

- [ ] **步骤 4：运行测试验证通过**

运行：`uv run --project pipeline pytest tests/test_digest.py tests/test_runner.py -v`
预期：全部 PASS（含 runner 回归——daily 渲染逐字节不变）

- [ ] **步骤 5：Commit**

```bash
git add pipeline/pipeline/digest.py pipeline/tests/test_digest.py
git commit -m "feat: allow custom digest title for seed batches"
```

---

### 任务 4：docling 全文适配函数（`seeds.py` 骨架）

**文件：**
- 创建：`pipeline/pipeline/seeds.py`
- 测试：`pipeline/tests/test_seeds.py`（创建，含共享 helper）

- [ ] **步骤 1：编写失败的测试**

创建 `pipeline/tests/test_seeds.py`：

```python
import subprocess
from datetime import date
from pathlib import Path

import pipeline.seeds as seeds
from pipeline.config import Keyword, Topics
from pipeline.enrich import DeepDive, Stage1
from pipeline.sources.base import Item

TOPICS = Topics(categories=["cs.DB"], keywords=[Keyword("text to sql", 5)],
                filter_min_weight=4, deep_dive_threshold=8, window_days=3)
TODAY = date(2026, 11, 1)


def _seed_item(n, title="seed paper"):
    return Item(id=f"arxiv:2305.0000{n}", source="arxiv", type="paper", title=title,
                authors=["Alice"], url=f"https://arxiv.org/abs/2305.0000{n}",
                published_date="2023-05-01", abstract="text to sql agent", version="v2")


def _write_inbox(tmp_repo, content):
    inbox = tmp_repo / "raw" / "inbox.txt"
    inbox.parent.mkdir(parents=True, exist_ok=True)
    inbox.write_text(content, encoding="utf-8")
    return inbox


class _FakeProc:
    def __init__(self, returncode=0):
        self.returncode = returncode


def test_fulltext_via_docling_reads_markdown(tmp_path, monkeypatch):
    pdf = tmp_path / "2305.03111.pdf"
    pdf.write_bytes(b"%PDF-fake")

    def fake_which(name):
        return "/opt/homebrew/bin/docling" if name == "docling" else None

    def fake_run(cmd, **kw):
        outdir = Path(cmd[cmd.index("-o") + 1])
        outdir.mkdir(parents=True, exist_ok=True)
        (outdir / "2305.03111.md").write_text("# 转出的全文", encoding="utf-8")
        return _FakeProc(0)

    monkeypatch.setattr(seeds.shutil, "which", fake_which)
    monkeypatch.setattr(seeds.subprocess, "run", fake_run)
    assert seeds._fulltext_via_docling(pdf) == "# 转出的全文"


def test_fulltext_via_docling_absent_cli_returns_none(tmp_path, monkeypatch):
    monkeypatch.setattr(seeds.shutil, "which", lambda name: None)
    assert seeds._fulltext_via_docling(tmp_path / "x.pdf") is None


def test_fulltext_via_docling_nonzero_exit_returns_none(tmp_path, monkeypatch):
    pdf = tmp_path / "2305.03111.pdf"
    pdf.write_bytes(b"%PDF-fake")
    monkeypatch.setattr(seeds.shutil, "which", lambda name: "/opt/homebrew/bin/docling")
    monkeypatch.setattr(seeds.subprocess, "run", lambda cmd, **kw: _FakeProc(1))
    assert seeds._fulltext_via_docling(pdf) is None


def test_fulltext_via_docling_timeout_returns_none(tmp_path, monkeypatch):
    pdf = tmp_path / "2305.03111.pdf"
    pdf.write_bytes(b"%PDF-fake")
    monkeypatch.setattr(seeds.shutil, "which", lambda name: "/opt/homebrew/bin/docling")

    def boom(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, 300)

    monkeypatch.setattr(seeds.subprocess, "run", boom)
    assert seeds._fulltext_via_docling(pdf) is None
```

- [ ] **步骤 2：运行测试验证失败**

运行：`uv run --project pipeline pytest tests/test_seeds.py -v`
预期：ERROR，`ModuleNotFoundError: No module named 'pipeline.seeds'`

- [ ] **步骤 3：编写实现**

创建 `pipeline/pipeline/seeds.py`：

```python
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
```

- [ ] **步骤 4：运行测试验证通过**

运行：`uv run --project pipeline pytest tests/test_seeds.py -v`
预期：4 passed

- [ ] **步骤 5：Commit**

```bash
git add pipeline/pipeline/seeds.py pipeline/tests/test_seeds.py
git commit -m "feat: add docling-based pdf fulltext adapter for seeds"
```

---

### 任务 5：`process_inbox` 主流程

**文件：**
- 修改：`pipeline/pipeline/seeds.py`（追加 `process_inbox` 与渲染/写回逻辑，补齐 imports）
- 测试：`pipeline/tests/test_seeds.py`（追加）

- [ ] **步骤 1：编写失败的测试**

在 `pipeline/tests/test_seeds.py` 末尾追加（imports 区补充）：

```python
import json
```

```python
def _patch_pipeline(monkeypatch, items, text_full="<p>full</p>", dive_ok=True,
                    fetch_error=None):
    """mock seeds 模块命名空间内的全部外部依赖；返回调用记录。"""
    calls = {"dive_texts": [], "pdf": []}

    def fake_fetch_by_id(http, ids):
        if fetch_error:
            raise fetch_error
        return [it for it in items if it.id.removeprefix("arxiv:") in ids]

    def fake_stage1(llm, fresh, chunk=20):
        return {it.id: Stage1(score=5, tldr="速览", problem="问题",
                              method="方法", conclusion="结论", details="细节")
                for it in fresh}

    def fake_deep(llm, it, text):
        calls["dive_texts"].append((it.id, text))
        if not dive_ok:
            raise ValueError("boom")
        return DeepDive(problem_definition="pd", fulltext=text is not None)

    def fake_pdf(http, aid, dest):
        calls["pdf"].append(aid)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"%PDF")
        return True

    monkeypatch.setattr(seeds, "fetch_by_id", fake_fetch_by_id)
    monkeypatch.setattr(seeds, "stage1", fake_stage1)
    monkeypatch.setattr(seeds, "deep_dive", fake_deep)
    monkeypatch.setattr(seeds, "download_pdf", fake_pdf)
    monkeypatch.setattr(seeds, "fetch_html", lambda http, aid: text_full)
    return calls


def test_process_inbox_happy_path(tmp_repo, monkeypatch):
    items = [_seed_item(1), _seed_item(2)]
    calls = _patch_pipeline(monkeypatch, items)
    _write_inbox(tmp_repo, "# 冷启动\nhttps://arxiv.org/abs/2305.00001\n2305.00002\n")

    out = seeds.process_inbox(tmp_repo, TOPICS, today=TODAY)

    assert out == tmp_repo / "raw/seeds/2026-11-01.md"
    md = out.read_text(encoding="utf-8")
    assert md.startswith("# 种子库 · 2026-11-01\n")
    assert "### [9] seed paper" in md            # 钦定分 9，非 stage1 的 5
    assert "## 待沉淀清单" in md
    assert "arxiv:2305.00001 — seed paper" in md
    lines = (tmp_repo / "raw/arxiv/index.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0]) == {"id": "arxiv:2305.00001", "date_seen": "2026-11-01",
                                    "score": 9, "status": "digested", "has_pdf": True,
                                    "version": "v2", "origin": "seed"}
    assert json.loads(lines[1])["id"] == "arxiv:2305.00002"
    assert (tmp_repo / "raw/arxiv/pdf/2026-11/2305.00001.pdf").exists()
    # 收件箱清空（成功行移除，注释行保留策略见 write_inbox：无失败则只剩注释）
    assert (tmp_repo / "raw/inbox.txt").read_text(encoding="utf-8") == "# 冷启动\n"


def test_process_inbox_skips_ids_already_in_ledger(tmp_repo, monkeypatch):
    (tmp_repo / "raw/arxiv").mkdir(parents=True, exist_ok=True)
    (tmp_repo / "raw/arxiv/index.jsonl").write_text(
        json.dumps({"id": "arxiv:2305.00001", "date_seen": "2026-10-30", "score": 7,
                    "status": "digested", "has_pdf": False, "version": "v1"}) + "\n",
        encoding="utf-8")
    items = [_seed_item(1), _seed_item(2)]
    calls = _patch_pipeline(monkeypatch, items)
    _write_inbox(tmp_repo, "2305.00001\n2305.00002\n")

    out = seeds.process_inbox(tmp_repo, TOPICS, today=TODAY)

    assert "已在账本，跳过：2305.00001" in out.read_text(encoding="utf-8")
    assert calls["dive_texts"][0][0] == "arxiv:2305.00002"  # 只有新 id 进深挖
    lines = (tmp_repo / "raw/arxiv/index.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert json.loads(lines[1])["id"] == "arxiv:2305.00002"
    assert (tmp_repo / "raw/inbox.txt").read_text(encoding="utf-8") == ""  # 两行都移除
```

- [ ] **步骤 2：运行测试验证失败**

运行：`uv run --project pipeline pytest tests/test_seeds.py -v`
预期：新增 2 个 FAIL（`AttributeError: module 'pipeline.seeds' has no attribute 'process_inbox'`），任务 4 的 4 个 PASS

- [ ] **步骤 3：编写实现**

`pipeline/pipeline/seeds.py` 的 import 区改为：

```python
import logging
import os
import shutil
import subprocess
import tempfile
from datetime import date, datetime
from pathlib import Path

import httpx

from .config import Topics
from .digest import EntryView, render_digest
from .enrich import (DeepSeekClient, Stage1, deep_dive, download_pdf,
                     extract_text, fetch_html, stage1)
from .inbox import parse_inbox, read_inbox, write_inbox
from .sources.arxiv import fetch_by_id
from .state import append_records, load_ledger
```

在 `_fulltext_via_docling` 之后追加：

```python
def _render_seed_batch(views, notes, today: date, threshold: int, first: bool) -> str:
    body = render_digest(today.isoformat(), views, threshold,
                         note="；".join(notes) or None,
                         title=f"# 种子库 · {today.isoformat()}" if first else "")
    return body if first else body + "\n"


def process_inbox(repo: Path, topics: Topics, today: date | None = None) -> Path | None:
    """消费收件箱（规格 §4.4）。空收件箱/API 整批失败 → 返回 None 且不写任何文件。"""
    today = today or date.today()
    inbox_path = repo / "raw" / "inbox.txt"
    text = read_inbox(inbox_path)
    if not text:
        return None
    ids, keep_lines = parse_inbox(text)
    garbage = [ln for ln in keep_lines if not ln.startswith("#")]
    if garbage:
        log.warning("收件箱存在无法解析的行（保留原处）：%s", garbage)
    if not ids:
        return None

    ledger_path = repo / "raw" / "arxiv" / "index.jsonl"
    ledger = load_ledger(ledger_path)
    skipped = [i for i in ids if f"arxiv:{i}" in ledger]
    todo = [i for i in ids if f"arxiv:{i}" not in ledger]

    views: list[EntryView] = []
    records: list[dict] = []
    failed: list[str] = []
    notes: list[str] = []
    if skipped:
        notes.append("已在账本，跳过：" + "、".join(skipped))
    if garbage:
        notes.append("收件箱无法解析的行已保留：" + "、".join(garbage))

    if todo:
        with httpx.Client(timeout=120,
                          headers={"User-Agent": "data-agent-workbench/0.1"}) as http:
            try:
                items = fetch_by_id(http, todo)
            except Exception:
                log.exception("种子元数据抓取失败，整批保留收件箱待重试")
                return None  # 收件箱未动，下次运行重试
            found = {it.id.removeprefix("arxiv:"): it for it in items}
            missing = [i for i in todo if i not in found]
            if missing:
                notes.append("API 未返回（保留重试）：" + "、".join(missing))
                failed.extend(missing)
            s1: dict[str, Stage1] = stage1(DeepSeekClient(), list(found.values()))
            abstract_only: list[str] = []
            for arxiv_id, it in found.items():
                pdf_rel: str | None = None
                try:
                    pdf_dest = (repo / "raw" / "arxiv" / "pdf" /
                                f"{today:%Y-%m}" / f"{arxiv_id}.pdf")
                    has_pdf = download_pdf(http, arxiv_id, pdf_dest)
                    if has_pdf:
                        pdf_rel = str(pdf_dest.relative_to(repo))
                    fulltext: str | None = None
                    try:
                        html = fetch_html(http, arxiv_id)
                    except Exception:
                        log.warning("种子 HTML 抓取失败 %s", it.id)
                        html = None
                    if html:
                        fulltext = extract_text(html)
                    elif has_pdf:
                        fulltext = _fulltext_via_docling(pdf_dest)
                    if not fulltext:
                        abstract_only.append(arxiv_id)
                    dive = deep_dive(DeepSeekClient(), it, fulltext)
                except Exception:
                    log.exception("种子处理失败 %s，保留收件箱重试", it.id)
                    failed.append(arxiv_id)
                    continue
                rec1 = s1.get(it.id) or Stage1(score=SEED_SCORE)
                seed_s1 = Stage1(score=SEED_SCORE, tldr=rec1.tldr, problem=rec1.problem,
                                 method=rec1.method, conclusion=rec1.conclusion,
                                 details=rec1.details)
                views.append(EntryView(item=it, stage1=seed_s1, dive=dive, pdf_path=pdf_rel))
                records.append({
                    "id": it.id, "date_seen": today.isoformat(), "score": SEED_SCORE,
                    "status": "digested", "has_pdf": bool(pdf_rel),
                    "version": it.version, "origin": "seed",
                })
            if abstract_only:
                notes.append("全文不可达（仅摘要深挖）：" + "、".join(abstract_only))

    seeds_path = repo / "raw" / "seeds" / f"{today.isoformat()}.md"
    if views or notes:
        first = not seeds_path.exists()
        body = _render_seed_batch(views, notes, today, topics.deep_dive_threshold, first)
        if first:
            merged = body
        else:
            stamp = datetime.now().strftime("%H:%M")
            merged = (seeds_path.read_text(encoding="utf-8").rstrip("\n") +
                      f"\n\n---\n\n## 追加批次 {stamp}（{len(views)} 篇）\n\n" + body)
        seeds_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = seeds_path.with_suffix(".md.tmp")
        tmp.write_text(merged, encoding="utf-8")
        os.replace(tmp, seeds_path)

    if records:
        append_records(ledger_path, records)
    write_inbox(inbox_path, keep_lines, failed)
    log.info("种子批次：%d 入库，%d 跳过，%d 失败保留", len(records), len(skipped), len(failed))
    return seeds_path
```

- [ ] **步骤 4：运行测试验证通过**

运行：`uv run --project pipeline pytest tests/test_seeds.py -v`
预期：6 passed

- [ ] **步骤 5：Commit**

```bash
git add pipeline/pipeline/seeds.py pipeline/tests/test_seeds.py
git commit -m "feat: process seed inbox with fixed score 9 and origin field"
```

---

### 任务 6：降级链与容错场景

**文件：**
- 测试：`pipeline/tests/test_seeds.py`（追加；实现已在任务 5 完成，本任务用测试逐项验证既有分支，失败则修实现）

- [ ] **步骤 1：编写失败的测试（先跑，看哪些分支缺）**

在 `pipeline/tests/test_seeds.py` 末尾追加：

```python
def test_process_inbox_html_404_falls_back_to_docling(tmp_repo, monkeypatch):
    items = [_seed_item(1)]
    calls = _patch_pipeline(monkeypatch, items, text_full=None)  # fetch_html → None

    def fake_docling(pdf_path):
        calls["docling"] = str(pdf_path)
        return "docling 转出的全文"

    monkeypatch.setattr(seeds, "_fulltext_via_docling", fake_docling)
    _write_inbox(tmp_repo, "2305.00001\n")

    seeds.process_inbox(tmp_repo, TOPICS, today=TODAY)

    assert calls["dive_texts"] == [("arxiv:2305.00001", "docling 转出的全文")]
    assert calls["docling"].endswith("2305.00001.pdf")


def test_process_inbox_abstract_only_when_docling_unavailable(tmp_repo, monkeypatch):
    items = [_seed_item(1)]
    calls = _patch_pipeline(monkeypatch, items, text_full=None)
    monkeypatch.setattr(seeds, "_fulltext_via_docling", lambda pdf: None)
    _write_inbox(tmp_repo, "2305.00001\n")

    out = seeds.process_inbox(tmp_repo, TOPICS, today=TODAY)

    assert calls["dive_texts"] == [("arxiv:2305.00001", None)]  # 摘要深挖
    md = out.read_text(encoding="utf-8")
    assert "全文不可达（仅摘要深挖）：2305.00001" in md
    assert "基于摘要" in md  # digest 折叠头标注


def test_process_inbox_item_failure_keeps_line(tmp_repo, monkeypatch):
    items = [_seed_item(1), _seed_item(2)]

    def fake_deep(llm, it, text):
        if it.id == "arxiv:2305.00001":
            raise ValueError("boom")
        return DeepDive(problem_definition="pd")

    calls = _patch_pipeline(monkeypatch, items)
    monkeypatch.setattr(seeds, "deep_dive", fake_deep)
    _write_inbox(tmp_repo, "2305.00001\n2305.00002\n")

    seeds.process_inbox(tmp_repo, TOPICS, today=TODAY)

    lines = (tmp_repo / "raw/arxiv/index.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(l)["id"] for l in lines] == ["arxiv:2305.00002"]  # 失败篇不入账
    assert (tmp_repo / "raw/inbox.txt").read_text(encoding="utf-8") == "2305.00001\n"


def test_process_inbox_missing_id_kept_for_retry(tmp_repo, monkeypatch):
    items = [_seed_item(2)]  # API 只返回 00002，请求里的 00001 缺失
    _patch_pipeline(monkeypatch, items)
    _write_inbox(tmp_repo, "2305.00001\n2305.00002\n")

    out = seeds.process_inbox(tmp_repo, TOPICS, today=TODAY)

    assert "API 未返回（保留重试）：2305.00001" in out.read_text(encoding="utf-8")
    assert (tmp_repo / "raw/inbox.txt").read_text(encoding="utf-8") == "2305.00001\n"


def test_process_inbox_fetch_error_keeps_everything(tmp_repo, monkeypatch):
    from pipeline.sources.arxiv import ArxivFetchError
    _patch_pipeline(monkeypatch, [], fetch_error=ArxivFetchError("down"))
    _write_inbox(tmp_repo, "2305.00001\n")

    assert seeds.process_inbox(tmp_repo, TOPICS, today=TODAY) is None
    assert (tmp_repo / "raw/inbox.txt").read_text(encoding="utf-8") == "2305.00001\n"
    assert not (tmp_repo / "raw/seeds").exists()


def test_process_inbox_missing_file_is_noop(tmp_repo, monkeypatch):
    assert seeds.process_inbox(tmp_repo, TOPICS, today=TODAY) is None
    assert not (tmp_repo / "raw/seeds").exists()
    assert not (tmp_repo / "raw/arxiv/index.jsonl").exists()
```

- [ ] **步骤 2：运行测试**

运行：`uv run --project pipeline pytest tests/test_seeds.py -v`
预期：理想情况 12 passed。若有用例 FAIL，说明任务 5 实现缺对应分支——按失败信息修 `seeds.py`（预期不需要大改：所有分支在任务 5 实现中已存在）。特别注意 `test_process_inbox_fetch_error_keeps_everything` 断言 `raw/seeds` 目录不存在——若实现中提前 mkdir 则调整实现顺序。

- [ ] **步骤 3：（如步骤 2 有 FAIL）最小修复实现**

按 FAIL 用例逐个修复 `pipeline/pipeline/seeds.py`，不改动已 PASS 用例覆盖的行为。

- [ ] **步骤 4：运行测试验证通过**

运行：`uv run --project pipeline pytest tests/test_seeds.py -v`
预期：12 passed

- [ ] **步骤 5：Commit**

```bash
git add pipeline/pipeline/seeds.py pipeline/tests/test_seeds.py
git commit -m "test: cover seed inbox degradation and retry scenarios"
```

---

### 任务 7：seeds digest 追加批次语义

**文件：**
- 测试：`pipeline/tests/test_seeds.py`（追加；实现已在任务 5，此为规格 §4.5 的专项验证）

- [ ] **步骤 1：编写失败的测试**

在 `pipeline/tests/test_seeds.py` 末尾追加：

```python
def test_process_inbox_second_batch_appends_without_rewrite(tmp_repo, monkeypatch):
    sentinel = tmp_repo / "raw/seeds/2026-11-01.md"
    sentinel.parent.mkdir(parents=True, exist_ok=True)
    sentinel.write_text("# 既有种子存档 不得被覆盖\n", encoding="utf-8")

    items = [_seed_item(1)]
    _patch_pipeline(monkeypatch, items)
    _write_inbox(tmp_repo, "2305.00001\n")

    out = seeds.process_inbox(tmp_repo, TOPICS, today=TODAY)

    md = out.read_text(encoding="utf-8")
    assert md.startswith("# 既有种子存档 不得被覆盖\n")          # 已有内容原样
    assert "## 追加批次 " in md and "（1 篇）" in md                # 批次节标题
    assert "### [9] seed paper" in md                              # 本批内容
    assert md.index("不得被覆盖") < md.index("## 追加批次")         # 顺序：旧在前
    assert not sentinel.with_suffix(".md.tmp").exists()


def test_process_inbox_empty_views_notes_only_still_writes(tmp_repo, monkeypatch):
    """全部 skip/缺失时也要留痕（注意区）。"""
    (tmp_repo / "raw/arxiv").mkdir(parents=True, exist_ok=True)
    (tmp_repo / "raw/arxiv/index.jsonl").write_text(
        json.dumps({"id": "arxiv:2305.00001", "date_seen": "2026-10-30", "score": 7,
                    "status": "digested", "has_pdf": False, "version": "v1"}) + "\n",
        encoding="utf-8")
    _patch_pipeline(monkeypatch, [])
    _write_inbox(tmp_repo, "2305.00001\n")

    out = seeds.process_inbox(tmp_repo, TOPICS, today=TODAY)

    md = out.read_text(encoding="utf-8")
    assert "已在账本，跳过：2305.00001" in md
```

- [ ] **步骤 2：运行测试**

运行：`uv run --project pipeline pytest tests/test_seeds.py -v`
预期：14 passed（实现已在任务 5 覆盖追加分支；FAIL 则修 `process_inbox` 的追加写入段）

- [ ] **步骤 3：（如有 FAIL）修复 `seeds.py` 追加写入段**

- [ ] **步骤 4：运行测试验证通过**

运行：`uv run --project pipeline pytest tests/test_seeds.py -v`
预期：14 passed

- [ ] **步骤 5：Commit**

```bash
git add pipeline/tests/test_seeds.py pipeline/pipeline/seeds.py
git commit -m "test: seed digest append semantics never rewrite"
```

---

### 任务 8：CLI 接线（run/backfill 前消费收件箱）

**文件：**
- 修改：`pipeline/pipeline/cli.py`（import 区 + `main` 中 sources 检查之后）
- 测试：`pipeline/tests/test_cli.py`（创建）

- [ ] **步骤 1：编写失败的测试**

创建 `pipeline/tests/test_cli.py`：

```python
from pathlib import Path

import pipeline.cli as cli
from tests.conftest import SOURCES_YAML, TOPICS_YAML


def _setup(tmp_repo, monkeypatch, order):
    (tmp_repo / "config/topics.yaml").write_text(TOPICS_YAML, encoding="utf-8")
    (tmp_repo / "config/sources.yaml").write_text(SOURCES_YAML, encoding="utf-8")
    monkeypatch.setattr(cli, "REPO_ROOT", tmp_repo)

    def fake_inbox(repo, topics, today=None):
        order.append("inbox")

    def fake_day(repo, topics, as_of=None):
        order.append("day")

    monkeypatch.setattr(cli, "process_inbox", fake_inbox)
    monkeypatch.setattr(cli, "run_day", fake_day)


def test_cli_run_consumes_inbox_before_daily(tmp_repo, monkeypatch):
    order = []
    _setup(tmp_repo, monkeypatch, order)
    assert cli.main(["run"]) == 0
    assert order == ["inbox", "day"]


def test_cli_backfill_consumes_inbox_before_days(tmp_repo, monkeypatch):
    order = []
    _setup(tmp_repo, monkeypatch, order)
    assert cli.main(["backfill", "--days", "1"]) == 0
    assert order == ["inbox", "day"]
```

- [ ] **步骤 2：运行测试验证失败**

运行：`uv run --project pipeline pytest tests/test_cli.py -v`
预期：FAIL，`AttributeError: module 'pipeline.cli' has no attribute 'process_inbox'`

- [ ] **步骤 3：编写实现**

修改 `pipeline/pipeline/cli.py`：

import 区（第 9-10 行）追加：

```python
from .seeds import process_inbox
```

`main` 中（原第 61-66 行区域），在 sources 检查之后、`if args.cmd == "run":` 之前插入一行：

```python
    process_inbox(REPO_ROOT, topics)

    if args.cmd == "run":
        run_day(REPO_ROOT, topics)
```

（即 `if "arxiv" not in sources.enabled: return 1` 与 `if args.cmd == "run":` 之间新增 `process_inbox(REPO_ROOT, topics)` 一行，其余不动。）

- [ ] **步骤 4：运行测试验证通过**

运行：`uv run --project pipeline pytest tests/test_cli.py -v`
预期：2 passed

- [ ] **步骤 5：Commit**

```bash
git add pipeline/pipeline/cli.py pipeline/tests/test_cli.py
git commit -m "feat: consume seed inbox at start of run and backfill"
```

---

### 任务 9：.gitignore 与 CLAUDE.md 文档

**文件：**
- 修改：`.gitignore`（末尾追加一行）
- 修改：`CLAUDE.md`（§2 目录地图 + 新增 §8，原 §8/§9 顺延）

- [ ] **步骤 1：修改 `.gitignore`**

读取 `.gitignore`，在末尾追加：

```
raw/inbox.txt
```

验证：`git check-ignore -v raw/inbox.txt` 输出匹配行；`git status --short` 中 `raw/inbox.txt` 不再可能出现在未跟踪列表。

- [ ] **步骤 2：修改 `CLAUDE.md` §2 目录地图**

在 `- raw/daily/YYYY-MM-DD.md — 每日 digest（分层速览 + 深挖产出存档），人读入口` 之后插入两行：

```markdown
- `raw/inbox.txt` — 种子收件箱（gitignore）：一行一条 arxiv 链接/id，`pipeline run` 自动消费
- `raw/seeds/YYYY-MM-DD.md` — 种子批次存档（与每日 digest 高分区同构，追加式）
```

- [ ] **步骤 3：新增 §8 并顺延节号**

在 `## 7. 升格通道` 一节之后插入新节，并把原 `## 8. lint 规程`、`## 9. commit 约定` 分别改为 `## 9. lint 规程`、`## 10. commit 约定`（正文无交叉引用 §8/§9，仅需改这两个标题）：

```markdown
## 8. 种子收件箱（事件驱动补种）

向 `raw/inbox.txt`（gitignore）追加 arxiv 链接或裸 id（一行一条，`#` 注释）即可补种重要文献。`pipeline run` / `backfill` 开头自动消费：按 id 抓元数据 → 完整深挖（全文三级降级：arxiv HTML → 本地 PDF + docling CLI → 仅摘要）→ 追加写入 `raw/seeds/YYYY-MM-DD.md` → 账本登记（`score=9`、`origin=seed`）。处理成功的行移出收件箱，失败的保留待下次重试；无法解析的行原样保留并警告。要立即处理可手动跑 `uv run --project pipeline --env-file .env pipeline run`（当日 daily digest 已存在时日程部分自动空转，只消费收件箱）。种子随后由 §6 提醒与 §4 ingest 正常沉淀，无任何特判。清单梳理约束：优先 2022-01 之后的文献。
```

- [ ] **步骤 4：验证文档一致性**

检查 `CLAUDE.md`：`grep -n "^## " CLAUDE.md` 应得到 §1–§10 连续编号；§2 目录地图含 `raw/inbox.txt` 与 `raw/seeds/` 两行。

- [ ] **步骤 5：Commit**

```bash
git add .gitignore CLAUDE.md
git commit -m "docs: seed inbox usage in CLAUDE.md and ignore inbox file"
```

---

### 任务 10：全量回归与冒烟

**文件：** 无新文件（验证任务）

- [ ] **步骤 1：全量测试**

运行：`uv run --project pipeline pytest -v`
预期：全部 PASS（原 11 个测试文件 + 新增 test_inbox/test_seeds/test_cli，总数约 40+），无 skip 无 xfail

- [ ] **步骤 2：docling 本机可用性冒烟**

运行：`which docling && docling --version`
预期：输出 `/opt/homebrew/bin/docling`（或等价路径）与 `Docling version: 2.x`。若不可用，`process_inbox` 会自动降级为摘要深挖（不影响正确性），但应在最终报告中注明。

- [ ] **步骤 3：CLI 冒烟**

运行：`uv run --project pipeline --env-file .env pipeline --help` 与 `uv run --project pipeline --env-file .env pipeline run --help`
预期：正常输出帮助文本，无导入错误。

- [ ] **步骤 4：真实端到端（可选，需要网络与 DeepSeek key）**

```bash
printf '2305.03111\n' > raw/inbox.txt
uv run --project pipeline --env-file .env pipeline run
```

预期：`raw/seeds/2026-11-01.md`（或当日日期）生成且含 `### [9]` 深挖；`raw/arxiv/pdf/2026-11/2305.03111.pdf` 落盘（BIRD 论文，2023-05 提交无 HTML 版，应走 docling 分支——此即 docling 真机验证）；账本新行含 `"origin": "seed"`；`raw/inbox.txt` 清空。验证后 `git log --oneline` 确认无意外提交；产物按 §10 commit 约定提交：`git add raw/ && git commit -m "daily: seed batch 2305.03111"`（PDF 目录已 gitignore，不会入库）。若暂不执行本步骤，注明"冷启动实跑时验证"。

- [ ] **步骤 5：收尾检查**

运行：`git status --short`——工作区应干净（或仅剩预期的 seed 产物）。
最终报告：列出新增模块/测试数量、全量测试结果、docling 冒烟结论、是否完成步骤 4。

---

## 自检记录

1. **规格覆盖度**：§4.1→任务1；§4.2→任务8；§4.3→任务2；§4.4→任务4/5/6；§4.5→任务3/5/7；§4.6→任务5；§4.7→计划范围外（会话层，头部注明）；§5 错误表逐行→任务1（垃圾行）/任务5（已入库跳过）/任务6（API 缺失、降级链、单篇失败、docling 不可用）/任务5（fetch 整批失败）；§7 测试计划 10 项→任务1(1)/任务2(3)/任务5(2,4)/任务6(6,8,9)/任务7(5,7)/任务8(10)；§8→任务9；§9 验收→任务10 + 冷启动实跑。
2. **占位符扫描**：无"待定/TODO/类似任务N"；任务 6/7 步骤 3 为条件修复步（先跑测试再决定），非占位符。
3. **类型一致性**：`parse_inbox(text)->tuple[list[str], list[str]]`、`write_inbox(path, keep_lines, failed_ids)`、`fetch_by_id(client, ids)->list[Item]`、`_fulltext_via_docling(pdf_path)->str|None`、`process_inbox(repo, topics, today=None)->Path|None`、`render_digest(..., note=None, title=None)`；seeds 测试 patch 目标均为 `pipeline.seeds` 命名空间（模块内 `from ... import` 导入），cli 测试 patch `pipeline.cli.process_inbox`/`run_day` 一致。
4. **已知执行注意**：任务 2 的 URL 断言用 `urllib.parse.unquote` 解码（httpx 会把查询参数中的逗号编码为 `%2C`）；任务 8 测试导入 `tests.conftest` 依赖 `tests/__init__.py` 存在（已确认存在）；任务 5 happy path 账本断言为逐行解析（账本每行一条 JSON）。
