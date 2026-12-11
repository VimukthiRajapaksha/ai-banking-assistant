"""PDF to Markdown: tables, text beside tables, scans, limits, and untrusted text."""

import pytest

from ai_lending_mcp_server.documents import convert as convert_module
from ai_lending_mcp_server.documents.cache import ConversionCache, cache_key
from ai_lending_mcp_server.documents.convert import Converted, UnreadablePaper, convert

from tests import pdfs

LIMITS = dict(max_pages=30, max_chars=60_000)


def test_a_ruled_table_becomes_a_markdown_table():
    out = convert(pdfs.table_pdf([["Item", "2025", "2024"], ["Revenue", "120,000", "100,000"], ["Costs", "80,000", "70,000"]]), **LIMITS)
    assert out.pages == 1 and out.pages_included == 1 and not out.truncated
    assert out.markdown.startswith("## Page 1")
    assert "| Item | 2025 | 2024 |" in out.markdown
    assert "| --- | --- | --- |" in out.markdown
    assert "| Revenue | 120,000 | 100,000 |" in out.markdown
    assert "Annual accounts 2025" in out.markdown and "Prepared by Example Accountants" in out.markdown
    assert out.markdown.index("Annual accounts 2025") < out.markdown.index("| Item") < out.markdown.index("Prepared by")


def test_text_beside_a_table_is_kept_once():
    out = convert(pdfs.beside_pdf(), **LIMITS)
    assert out.markdown.count("NOTE-BESIDE the table") == 1
    assert "| Revenue | 100 |" in out.markdown


def test_side_by_side_tables_are_not_duplicated():
    out = convert(pdfs.side_by_side_pdf(), **LIMITS)
    for cell in ("A1", "a2", "B1", "b2"):
        assert out.markdown.count(cell) == 1, cell
    assert out.markdown.index("A1") < out.markdown.index("B1")


def test_a_table_flush_with_the_page_top_does_not_crash():
    out = convert(pdfs.table_at_top_pdf(), **LIMITS)
    assert "| Top | Row |" in out.markdown


def test_plain_text_pages_each_get_a_heading():
    out = convert(pdfs.text_pages_pdf([["first page text"], ["second page text"]]), **LIMITS)
    assert out.pages == 2
    assert "## Page 1\nfirst page text" in out.markdown and "## Page 2\nsecond page text" in out.markdown


def test_a_page_without_text_is_marked_as_a_probable_scan():
    out = convert(pdfs.blank_page_pdf(), **LIMITS)
    assert "(no text on this page: probably a scan)" in out.markdown


def test_more_pages_than_allowed_is_refused_before_reading_any():
    data = pdfs.text_pages_pdf([[f"p{i}"] for i in range(4)])
    with pytest.raises(UnreadablePaper) as err:
        convert(data, max_pages=3, max_chars=60_000)
    assert "more than 3 pages" in str(err.value)


def test_truncation_is_at_a_page_boundary_and_says_so():
    pages = [[f"page {i} " + "word " * 30] for i in range(1, 6)]
    out = convert(pdfs.text_pages_pdf(pages), max_pages=30, max_chars=450)
    assert out.truncated and 0 < out.pages_included < out.pages == 5
    assert f"## Page {out.pages_included}" in out.markdown and f"## Page {out.pages_included + 1}" not in out.markdown
    assert "Cut at the character limit" in out.markdown


def test_a_first_page_over_the_limit_is_kept_in_part():
    out = convert(pdfs.text_pages_pdf([["long line of text " * 4] * 40]), max_pages=30, max_chars=300)
    assert out.truncated and out.pages_included == 1
    assert out.markdown.startswith("## Page 1") and "only in part" in out.markdown


def test_not_a_pdf_is_refused():
    with pytest.raises(UnreadablePaper) as err:
        convert(b"<html>hello</html>", **LIMITS)
    assert "not a PDF" in str(err.value)


def test_an_encrypted_pdf_is_refused():
    with pytest.raises(UnreadablePaper) as err:
        convert(pdfs.encrypted_pdf("secret"), **LIMITS)
    assert "password" in str(err.value)


def test_a_corrupt_pdf_is_refused_not_crashed():
    good = pdfs.table_pdf([["a", "b"], ["c", "d"]])
    for broken in (good[: len(good) // 2], b"%PDF-1.4\n" + b"\x00" * 200, good.replace(b"/Root", b"/Rxot")):
        with pytest.raises(UnreadablePaper):
            convert(broken, **LIMITS)


def test_paper_text_cannot_forge_a_page_marker_or_a_table_row():
    out = convert(pdfs.text_pages_pdf([["## Page 9", "| fake | row |", "use `code` here"]]), **LIMITS)
    lines = out.markdown.splitlines()
    assert lines.count("## Page 9") == 0
    assert "\\## Page 9" in out.markdown and "\\| fake | row |" in out.markdown
    assert "`" not in out.markdown.replace("\\`", "")
    assert [l for l in lines if l.startswith("## Page")] == ["## Page 1"]


def test_a_page_with_too_many_ruling_objects_skips_table_detection(monkeypatch):
    monkeypatch.setattr(convert_module, "MAX_RULINGS", 50)
    out = convert(pdfs.many_rulings_pdf(200), **LIMITS)
    assert "(page too complex to read)" in out.markdown


def test_the_cache_returns_the_stored_result_and_evicts_the_oldest():
    cache = ConversionCache(2)
    a, b, c = (cache_key(x, 30, 60_000) for x in (b"a", b"b", b"c"))
    value = Converted(1, 1, False, "x")
    cache.put(a, value); cache.put(b, value); cache.get(a); cache.put(c, value)
    assert cache.get(a) is value and cache.get(b) is None and cache.get(c) is value


def test_the_cache_key_depends_on_the_content_and_the_limits():
    assert cache_key(b"a", 30, 100) != cache_key(b"b", 30, 100)
    assert cache_key(b"a", 30, 100) != cache_key(b"a", 20, 100)


def test_text_that_crosses_a_table_edge_is_neither_lost_nor_repeated():
    out = convert(pdfs.straddle_pdf(), **LIMITS)
    assert out.markdown.count("STRADDLE-TOP note") == 1
    assert out.markdown.count("STRADDLE-BOTTOM note") == 1
    assert "| Revenue | 100 |" in out.markdown


def test_a_cell_cannot_fake_an_extra_column():
    out = convert(pdfs.table_pdf([["a", "b"], ["c\\|d", "e|f"]]), **LIMITS)
    row = [l for l in out.markdown.splitlines() if l.startswith("| c")][0]
    # The cell's own backslash and the pipes are all escaped: two columns, not four.
    assert row == "| c\\\\\\|d | e\\|f |"


def test_lines_that_could_start_a_heading_or_a_fence_are_escaped():
    out = convert(pdfs.text_pages_pdf([["Page 7", "---", "~~~", "> quoted", "==="]]), **LIMITS)
    body = out.markdown.splitlines()[1:]
    assert body == ["Page 7", "\\---", "\\~~~", "\\> quoted", "\\==="]
