import pytest

from app.modules.content import bible


@pytest.mark.parametrize(
    ("text", "usfm"),
    [
        ("João 3.16-21", ["JHN.3.16-21"]),
        ("João 3:16", ["JHN.3.16"]),
        ("Salmos 23", ["PSA.23"]),
        ("Sl 23.1-6", ["PSA.23.1-6"]),
        ("1 Coríntios 13", ["1CO.13"]),
        ("1Co 13.4-7", ["1CO.13.4-7"]),
        ("Gênesis 1-2", ["GEN.1", "GEN.2"]),
        ("Mateus 5.1-7.29", None),
    ],
)
def test_references_become_usfm_passages(text, usfm):
    parsed = bible.parse(text)
    assert (None if parsed is None else [p.usfm for p in parsed]) == usfm


def test_range_across_chapters_is_asked_one_chapter_at_a_time():
    assert [p.usfm for p in bible.parse("João 14.31-15.2")] == ["JHN.14.31-999", "JHN.15.1-2"]


@pytest.mark.parametrize("text", ["", "Texto qualquer", "João", "João 0", "Livro 3.16", "João 3.21-16"])
def test_unknown_references_are_not_understood(text):
    assert bible.parse(text) is None


def test_license_limit_is_two_chapters_or_25_verses():
    assert bible.within_license(bible.parse("João 3.16-21"))
    assert bible.within_license(bible.parse("Salmos 119.1-25"))
    assert not bible.within_license(bible.parse("Salmos 119.1-26"))
    assert bible.within_license(bible.parse("Gênesis 1-2"))
    assert not bible.within_license(bible.parse("Gênesis 1-3"))
