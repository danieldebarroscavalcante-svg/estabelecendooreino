"""NVI text from the YouVersion Platform API (Biblica fast-track license, docs/juridico/biblia-nvi.md).

License rules that shape this module:
- the text is fetched when someone reads and is not stored: it lives in memory for a few minutes only, never in the
  database or in a file;
- at most two chapters or 25 verses per reading (see bible.within_license);
- the copyright notice that the API returns for the version travels with every passage;
- the server calls the API, so the reader's browser never talks to YouVersion for the text.
"""

import time

import httpx

from app.core.config import get_settings
from app.modules.content import bible

NVI_VERSION_ID = 129
PASSAGE_TTL = 600  # seconds the text stays in memory
ATTRIBUTION_TTL = 3600
STYLESHEET = "https://cdn.youversion.com/platform/1/bible.css"
BIBLICA_URL = "https://www.biblica.com"

_memory: dict[str, tuple[float, object]] = {}


class Unavailable(Exception):
    """The API did not give the text (off, not licensed, rate limited, down). The app falls back to the link."""


def enabled() -> bool:
    return bool(get_settings().yvp_app_key.get_secret_value())


def _get(path: str, params: dict | None = None) -> dict | None:
    """One GET. Returns the JSON body, None for 204 (no content); raises Unavailable for anything else."""
    headers = {"X-YVP-App-Key": get_settings().yvp_app_key.get_secret_value(), "Accept": "application/json"}
    try:
        response = httpx.get(f"{get_settings().yvp_base_url}{path}", headers=headers, params=params, timeout=8.0)
    except httpx.HTTPError as exc:
        raise Unavailable("network") from exc
    if response.status_code == 204:
        return None
    # 401/403 (key or license), 404 (verse that does not exist), 429 (plain text, rate limit) and 5xx all mean "not now".
    if response.status_code != 200:
        raise Unavailable(str(response.status_code))
    try:
        return response.json()
    except ValueError as exc:
        raise Unavailable("body") from exc


def _cached(key: str, ttl: int, load):
    now = time.monotonic()
    hit = _memory.get(key)
    if hit and hit[0] > now:
        return hit[1]
    value = load()
    _memory[key] = (now + ttl, value)
    return value


def clear_memory() -> None:
    _memory.clear()


def attribution() -> str:
    def load() -> str:
        body = _get(f"/bibles/{NVI_VERSION_ID}") or {}
        text = (body.get("copyright") or "").strip() or (body.get("promotional_content") or "").strip()
        if not text:
            raise Unavailable("attribution")  # without the notice the text must not be shown
        return text

    return _cached("attribution", ATTRIBUTION_TTL, load)


def _verses_in_chapter(book: str, chapter: int) -> int:
    def load() -> int:
        total, token = 0, None
        for _ in range(5):
            params = {"page_size": 99, **({"page_token": token} if token else {})}
            body = _get(f"/bibles/{NVI_VERSION_ID}/books/{book}/chapters/{chapter}/verses", params) or {}
            total += len(body.get("data") or [])
            token = body.get("next_page_token")
            if not token:
                break
        if total == 0:
            raise Unavailable("verses")
        return total

    return _cached(f"verses:{book}.{chapter}", ATTRIBUTION_TTL, load)


def _passage_html(passage: bible.Passage) -> str:
    usfm = passage.usfm
    if passage.last == bible.OPEN_END:  # "from verse N to the end of the chapter"
        usfm = bible.Passage(passage.book, passage.chapter, passage.first, _verses_in_chapter(passage.book, passage.chapter)).usfm

    def load() -> str:
        body = _get(f"/bibles/{NVI_VERSION_ID}/passages/{usfm}", {"format": "html"}) or {}
        html = body.get("content")
        if not html:
            raise Unavailable("empty")
        return html

    return _cached(f"passage:{usfm}", PASSAGE_TTL, load)


def read(reference: str) -> dict:
    """The text of a reference, or {"available": False, "reason": ...}. Never raises: the page has the link as backup."""
    if not enabled():
        return {"available": False, "reason": "off"}
    passages = bible.parse(reference)
    if passages is None:
        return {"available": False, "reason": "reference"}
    if not bible.within_license(passages):
        return {"available": False, "reason": "too_long"}
    try:
        notice = attribution()
        html = [_passage_html(p) for p in passages]
    except Unavailable:
        return {"available": False, "reason": "unavailable"}
    return {"available": True, "html": html, "attribution": notice, "biblica_url": BIBLICA_URL, "stylesheet": STYLESHEET, "version": "NVI"}
