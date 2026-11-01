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
