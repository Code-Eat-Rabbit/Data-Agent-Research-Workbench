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
