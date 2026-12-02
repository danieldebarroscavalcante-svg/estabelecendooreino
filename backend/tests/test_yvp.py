"""NVI text from the YouVersion API: off by default, license limits, notice always shown, nothing stored."""

import pytest
from pydantic import SecretStr

from app.core.config import get_settings
from app.modules.content import yvp
from tests.conftest import make_account, sign_in

URL = "/api/v1/content/bible"


@pytest.fixture(autouse=True)
def fresh_memory():
    yvp.clear_memory()
    yield
    yvp.clear_memory()


@pytest.fixture
def api_on(monkeypatch):
    monkeypatch.setattr(get_settings(), "yvp_app_key", SecretStr("test-key"))
    calls: list[tuple[str, dict | None]] = []

    def fake_get(path, params=None):
        calls.append((path, params))
        if path == "/bibles/129":
            return {"copyright": "Nova Versão Internacional® © Biblica, Inc."}
        if "/verses" in path:
            return {"data": [{} for _ in range(30)]}
        return {"content": f"<p>{path.rsplit('/', 1)[-1]}</p>"}

    monkeypatch.setattr(yvp, "_get", fake_get)
    return calls


def reader(client, db):
    sign_in(client, db, make_account(db, "leitor@exemplo.com", "Leitor"))


def test_off_without_a_key(client, db):
    reader(client, db)
    assert client.get(URL, params={"ref": "João 3.16"}).json() == {"available": False, "reason": "off"}


def test_text_comes_with_the_notice_and_the_biblica_link(client, db, api_on):
    reader(client, db)
    body = client.get(URL, params={"ref": "João 3.16-21"}).json()
    assert body["available"] is True
    assert body["html"] == ["<p>JHN.3.16-21</p>"]
    assert "Biblica" in body["attribution"]
    assert body["biblica_url"] == "https://www.biblica.com"
    assert ("/bibles/129/passages/JHN.3.16-21", {"format": "html"}) in api_on


def test_range_across_chapters_asks_the_real_last_verse(client, db, api_on):
    reader(client, db)
    body = client.get(URL, params={"ref": "João 14.31-15.2"}).json()
    assert body["html"] == ["<p>JHN.14.31-30</p>", "<p>JHN.15.1-2</p>"]
    assert any(path.endswith("/books/JHN/chapters/14/verses") for path, _ in api_on)


def test_reference_above_the_license_limit_is_not_shown(client, db, api_on):
    reader(client, db)
    assert client.get(URL, params={"ref": "Salmos 119.1-40"}).json() == {"available": False, "reason": "too_long"}
    assert not any("/passages/" in path for path, _ in api_on)


def test_unknown_reference_falls_back_to_the_link(client, db, api_on):
    reader(client, db)
    assert client.get(URL, params={"ref": "Texto qualquer"}).json()["reason"] == "reference"


def test_text_is_not_shown_without_the_notice(client, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "yvp_app_key", SecretStr("test-key"))
    monkeypatch.setattr(yvp, "_get", lambda path, params=None: {"copyright": ""} if path == "/bibles/129" else {"content": "<p>x</p>"})
    reader(client, db)
    assert client.get(URL, params={"ref": "João 3.16"}).json() == {"available": False, "reason": "unavailable"}


def test_api_failure_falls_back_to_the_link(client, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "yvp_app_key", SecretStr("test-key"))

    def down(path, params=None):
        raise yvp.Unavailable("429")

    monkeypatch.setattr(yvp, "_get", down)
    reader(client, db)
    assert client.get(URL, params={"ref": "João 3.16"}).json() == {"available": False, "reason": "unavailable"}


def test_text_is_kept_in_memory_for_a_few_minutes_only(client, db, api_on):
    reader(client, db)
    client.get(URL, params={"ref": "João 3.16"})
    client.get(URL, params={"ref": "João 3.16"})
    assert len([c for c in api_on if "/passages/" in c[0]]) == 1


def test_anonymous_people_do_not_read_it(client):
    assert client.get(URL, params={"ref": "João 3.16"}).status_code in (401, 403)
