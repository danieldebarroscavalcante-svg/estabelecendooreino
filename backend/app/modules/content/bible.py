"""Turn a Portuguese reference ("João 3.16-21") into the passages the YouVersion API accepts.

The API takes USFM ids ("JHN.3.16-21") and refuses a range that crosses a chapter, so a reference is cut into
one request per chapter. The Biblica license limits what one person sees at a time to two chapters or 25 verses,
whichever is greater; a reference above that is not shown inside the app (the link to YouVersion remains).
"""

import re
import unicodedata
from dataclasses import dataclass

MAX_CHAPTERS = 2
MAX_VERSES = 25
OPEN_END = 999  # "to the end of the chapter": the real last verse is looked up when the text is fetched

# (USFM code, names people write). Names are compared without accents, case or dots.
_BOOKS: list[tuple[str, list[str]]] = [
    ("GEN", ["gênesis", "genesis", "gn"]),
    ("EXO", ["êxodo", "exodo", "ex"]),
    ("LEV", ["levítico", "levitico", "lv"]),
    ("NUM", ["números", "numeros", "nm"]),
    ("DEU", ["deuteronômio", "deuteronomio", "dt"]),
    ("JOS", ["josué", "josue", "js"]),
    ("JDG", ["juízes", "juizes", "jz"]),
    ("RUT", ["rute", "rt"]),
    ("1SA", ["1 samuel", "1sm"]),
    ("2SA", ["2 samuel", "2sm"]),
    ("1KI", ["1 reis", "1rs"]),
    ("2KI", ["2 reis", "2rs"]),
    ("1CH", ["1 crônicas", "1 cronicas", "1cr"]),
    ("2CH", ["2 crônicas", "2 cronicas", "2cr"]),
    ("EZR", ["esdras", "ed"]),
    ("NEH", ["neemias", "ne"]),
    ("EST", ["ester", "et"]),
    ("JOB", ["jó", "jo", "job"]),
    ("PSA", ["salmos", "salmo", "sl"]),
    ("PRO", ["provérbios", "proverbios", "pv"]),
    ("ECC", ["eclesiastes", "ec"]),
    ("SNG", ["cântico dos cânticos", "cantares", "cantico dos canticos", "ct"]),
    ("ISA", ["isaías", "isaias", "is"]),
    ("JER", ["jeremias", "jr"]),
    ("LAM", ["lamentações", "lamentacoes", "lm"]),
    ("EZK", ["ezequiel", "ez"]),
    ("DAN", ["daniel", "dn"]),
    ("HOS", ["oseias", "oséias", "os"]),
    ("JOL", ["joel", "jl"]),
    ("AMO", ["amós", "amos", "am"]),
    ("OBA", ["obadias", "ob"]),
    ("JON", ["jonas", "jn"]),
    ("MIC", ["miqueias", "miquéias", "mq"]),
    ("NAM", ["naum", "na"]),
    ("HAB", ["habacuque", "hc"]),
    ("ZEP", ["sofonias", "sf"]),
    ("HAG", ["ageu", "ag"]),
    ("ZEC", ["zacarias", "zc"]),
    ("MAL", ["malaquias", "ml"]),
    ("MAT", ["mateus", "mt"]),
    ("MRK", ["marcos", "mc"]),
    ("LUK", ["lucas", "lc"]),
    ("JHN", ["joão", "joao", "jo"]),
    ("ACT", ["atos", "atos dos apóstolos", "at"]),
    ("ROM", ["romanos", "rm"]),
    ("1CO", ["1 coríntios", "1 corintios", "1co"]),
    ("2CO", ["2 coríntios", "2 corintios", "2co"]),
    ("GAL", ["gálatas", "galatas", "gl"]),
    ("EPH", ["efésios", "efesios", "ef"]),
    ("PHP", ["filipenses", "fp"]),
    ("COL", ["colossenses", "cl"]),
    ("1TH", ["1 tessalonicenses", "1ts"]),
    ("2TH", ["2 tessalonicenses", "2ts"]),
    ("1TI", ["1 timóteo", "1 timoteo", "1tm"]),
    ("2TI", ["2 timóteo", "2 timoteo", "2tm"]),
    ("TIT", ["tito", "tt"]),
    ("PHM", ["filemom", "fm"]),
    ("HEB", ["hebreus", "hb"]),
    ("JAS", ["tiago", "tg"]),
    ("1PE", ["1 pedro", "1pe", "1pd"]),
    ("2PE", ["2 pedro", "2pe", "2pd"]),
    ("1JN", ["1 joão", "1 joao", "1jo"]),
    ("2JN", ["2 joão", "2 joao", "2jo"]),
    ("3JN", ["3 joão", "3 joao", "3jo"]),
    ("JUD", ["judas", "jd"]),
    ("REV", ["apocalipse", "ap"]),
]


def _norm(value: str) -> str:
    text = unicodedata.normalize("NFD", value.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", text.replace(".", " ")).strip()


_BY_NAME = {_norm(name): code for code, names in _BOOKS for name in names}


@dataclass(frozen=True)
class Passage:
    """One request to the API: a single chapter, whole or a verse range."""

    book: str
    chapter: int
    first: int | None = None  # None = whole chapter
    last: int | None = None

    @property
    def usfm(self) -> str:
        if self.first is None:
            return f"{self.book}.{self.chapter}"
        if self.last is None or self.last == self.first:
            return f"{self.book}.{self.chapter}.{self.first}"
        return f"{self.book}.{self.chapter}.{self.first}-{self.last}"


_REF = re.compile(
    r"""^(?P<book>(?:[123]\s*)?[^\d]+?)\s*
        (?P<c1>\d{1,3})
        (?:[.:,]\s*(?P<v1>\d{1,3}))?
        (?:\s*[-–]\s*(?:(?P<c2>\d{1,3})\s*[.:,]\s*)?(?P<v2>\d{1,3}))?$""",
    re.VERBOSE,
)


def parse(reference: str) -> list[Passage] | None:
    """The passages of one reference, or None when it is not understood (the app then shows only the link)."""
    match = _REF.match(" ".join(reference.split()))
    if match is None:
        return None
    book = _BY_NAME.get(_norm(match["book"]))
    if book is None:
        return None
    c1, v1, c2, v2 = (int(match[k]) if match[k] else None for k in ("c1", "v1", "c2", "v2"))
    if c1 == 0 or (v1 == 0) or (c2 == 0) or (v2 == 0):
        return None
    if v1 is None:
        if v2 is None:  # "Salmos 23"
            return [Passage(book, c1)]
        # "João 3-4": the number after the dash is a chapter
        if v2 < c1:
            return None
        return [Passage(book, chapter) for chapter in range(c1, v2 + 1)]
    if v2 is None:  # "João 3.16"
        return [Passage(book, c1, v1, v1)]
    if c2 is None or c2 == c1:  # "João 3.16-21"
        if v2 < v1:
            return None
        return [Passage(book, c1, v1, v2)]
    if c2 < c1 or c2 - c1 > 1:
        return None
    # "João 14.31-15.2": the API refuses a range across chapters, so each chapter is asked apart.
    # The end of the first chapter is not known here, so the first part is "from verse v1 to the end".
    return [Passage(book, c1, v1, OPEN_END), Passage(book, c2, 1, v2)]


def within_license(passages: list[Passage]) -> bool:
    """Two chapters or 25 verses at most for one person at a time (Biblica license)."""
    if len({(p.book, p.chapter) for p in passages}) > MAX_CHAPTERS:
        return False
    if any(p.first is None for p in passages):
        return True  # whole chapters: already inside two chapters
    verses = sum((p.last or p.first) - p.first + 1 for p in passages if p.last != OPEN_END)
    return verses <= MAX_VERSES
