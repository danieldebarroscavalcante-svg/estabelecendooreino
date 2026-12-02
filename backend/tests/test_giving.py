"""Contributions by Pix and service offerings (M6: F1-30, F1-31, ADR 0011)."""

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.core.email import memory_sender
from app.core.time import local_tz, utcnow
from app.modules.giving import pix
from app.modules.giving import service as giving
from app.modules.giving.models import Donation
from app.modules.people import records
from tests.conftest import make_account, sign_in

ME = "/api/v1/me/giving"
TREASURY = "/api/v1/giving"


def treasurer(client, db, email="tes@exemplo.com"):
    account = make_account(db, email, "Tesouraria", roles=[("treasurer", "church", None)])
    sign_in(client, db, account)
    return account


def member(client, db, email="membro@exemplo.com", name="Maria Souza"):
    account = make_account(db, email, name)
    sign_in(client, db, account)
    return account


def fund_id(client, name="Dízimo"):
    return next(f["id"] for f in client.get(ME).json()["funds"] if f["name"] == name)


def test_pix_payload_follows_the_br_code():
    code = pix.payload(key="32075447000116", name="Estabelecendo o Reino", city="São Paulo", amount=Decimal("150"), txid="MERABC123", description="Dízimo")
    assert code.startswith("000201")
    assert "0014br.gov.bcb.pix" in code and "011432075447000116" in code
    assert "5406150.00" in code and "5303986" in code and "5802BR" in code
    assert "5921ESTABELECENDO O REINO" in code and "6009SAO PAULO" in code
    assert "62130509MERABC123" in code
    assert code[-8:-4] == "6304" and pix.crc16(code[:-4]) == code[-4:]
    assert pix.crc16("123456789") == "29B1"  # reference value of CRC16-CCITT-FALSE


def test_member_gives_and_gets_the_qr(client, db):
    giving.ensure_funds(db)
    member(client, db)
    data = client.get(ME).json()
    assert [f["name"] for f in data["funds"]] == ["Dízimo", "Oferta", "Missões"]
    donation = client.post(ME, json={"fund_id": fund_id(client), "amount": "150,00"}).json()
    assert (donation["status"], donation["amount"], donation["fund"]) == ("aguardando", "150.00", "Dízimo")
    assert donation["txid"].startswith("MER") and donation["txid"] in donation["pix"]["copy_paste"]
    assert donation["pix"]["qr_image"].startswith("data:image/svg+xml")
    assert [i["status"] for i in client.get(ME).json()["items"]] == ["aguardando"]
    # Did not pay: cancels and it leaves the history.
    assert client.post(f"{ME}/{donation['id']}/cancel").json()["status"] == "cancelada"
    assert client.get(ME).json()["items"] == []


def test_amount_limits(client, db):
    giving.ensure_funds(db)
    member(client, db)
    assert client.post(ME, json={"fund_id": fund_id(client), "amount": "0,50"}).status_code == 400
    assert client.post(ME, json={"fund_id": fund_id(client), "amount": "abc"}).status_code == 400


def test_treasury_confirms_and_the_member_gets_the_receipt(client, db):
    giving.ensure_funds(db)
    maria = member(client, db)
    first = client.post(ME, json={"fund_id": fund_id(client), "amount": "150"}).json()
    second = client.post(ME, json={"fund_id": fund_id(client, "Missões"), "amount": "50"}).json()

    treasurer(client, db)
    waiting = client.get(f"{TREASURY}/donations", params={"status": "aguardando"}).json()
    assert [(w["person"]["name"], w["amount"]) for w in waiting] == [("Maria Souza", "50.00"), ("Maria Souza", "150.00")]
    memory_sender.sent.clear()
    today = utcnow().astimezone(local_tz()).date()
    confirmed = client.post(f"{TREASURY}/donations/{first['id']}/confirm", json={"paid_on": str(today)}).json()
    assert confirmed["status"] == "confirmada" and confirmed["receipt_number"] == f"{today.year}-000001"
    [mail] = memory_sender.sent
    assert mail.to == "membro@exemplo.com" and f"{today.year}-000001" in mail.text and "R$ 150,00" in mail.text
    # The member paid another amount: the treasury fixes it and the receipt has what really came in.
    fixed = client.post(f"{TREASURY}/donations/{second['id']}/confirm", json={"paid_on": str(today), "amount": "55"}).json()
    assert (fixed["amount"], fixed["receipt_number"]) == ("55.00", f"{today.year}-000002")
    assert client.post(f"{TREASURY}/donations/{first['id']}/confirm", json={"paid_on": str(today)}).status_code == 409
    assert client.post(f"{TREASURY}/donations/{first['id']}/confirm", json={"paid_on": str(today + timedelta(days=2))}).status_code == 409

    sign_in(client, db, maria)
    history = client.get(ME).json()
    assert {i["receipt_number"] for i in history["items"]} == {f"{today.year}-000001", f"{today.year}-000002"}
    assert history["year_total"] == "205.00"
    receipt = client.get(f"{ME}/{first['id']}").json()
    assert receipt["person"]["name"] == "Maria Souza" and "pix" not in receipt


def test_not_found_and_stale_qr_codes(client, db):
    giving.ensure_funds(db)
    member(client, db)
    a = client.post(ME, json={"fund_id": fund_id(client), "amount": "10"}).json()
    b = client.post(ME, json={"fund_id": fund_id(client), "amount": "20"}).json()
    treasurer(client, db)
    assert client.post(f"{TREASURY}/donations/{a['id']}/not-found").json()["status"] == "nao_encontrada"
    # A QR never paid leaves the waiting list after 30 days.
    old = db.scalar(select(Donation).where(Donation.public_id == records._uuid(b["id"])))
    old.created_at = utcnow() - timedelta(days=31)
    db.flush()
    assert giving.expire_stale(db) == 1
    assert client.get(f"{TREASURY}/donations", params={"status": "aguardando"}).json() == []
    # The treasury can still confirm it if it shows up later in the statement.
    assert (
        client.post(f"{TREASURY}/donations/{b['id']}/confirm", json={"paid_on": str(utcnow().astimezone(local_tz()).date())}).json()["status"] == "confirmada"
    )


def test_manual_contribution_and_anonymous_envelope(client, db):
    giving.ensure_funds(db)
    joao = records.create(db, {"full_name": "João Lima", "cpf": "52998224725"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    db.flush()
    treasurer(client, db)
    found = client.get(f"{TREASURY}/people", params={"q": "joao"}).json()
    assert found[0]["cpf"] == "52998224725"
    dizimo = next(f["id"] for f in client.get(f"{TREASURY}/funds").json() if f["name"] == "Dízimo")
    named = client.post(
        f"{TREASURY}/donations",
        json={
            "person_id": str(joao.public_id),
            "fund_id": dizimo,
            "amount": "200",
            "method": "dinheiro",
            "paid_on": str(utcnow().astimezone(local_tz()).date()),
        },
    ).json()
    assert (named["status"], named["method"], named["person"]["name"]) == ("confirmada", "Dinheiro", "João Lima")
    anonymous = client.post(
        f"{TREASURY}/donations", json={"fund_id": dizimo, "amount": "30", "method": "dinheiro", "paid_on": str(utcnow().astimezone(local_tz()).date())}
    ).json()
    assert anonymous["person"] is None and anonymous["receipt_number"]


def test_offerings_and_month_totals(client, db):
    giving.ensure_funds(db)
    member(client, db)
    d = client.post(ME, json={"fund_id": fund_id(client), "amount": "100"}).json()
    treasurer(client, db)
    today = utcnow().astimezone(local_tz()).date()
    client.post(f"{TREASURY}/donations/{d['id']}/confirm", json={"paid_on": str(today)})
    funds = {f["name"]: f["id"] for f in client.get(f"{TREASURY}/funds").json()}
    client.post(
        f"{TREASURY}/offerings",
        json={"received_on": str(today), "fund_id": funds["Oferta"], "method": "dinheiro", "amount": "320,50", "counted_by": "Ana e Bia"},
    )
    client.post(f"{TREASURY}/offerings", json={"received_on": str(today), "fund_id": funds["Dízimo"], "method": "pix", "amount": "80"})
    assert [o["amount"] for o in client.get(f"{TREASURY}/offerings").json()] == ["80.00", "320.50"]
    summary = client.get(f"{TREASURY}/summary").json()
    by_fund = {f["fund"]: (f["contributions"], f["offerings"], f["total"]) for f in summary["funds"]}
    assert by_fund["Dízimo"] == ("100.00", "80.00", "180.00") and by_fund["Oferta"] == ("0.00", "320.50", "320.50")
    assert summary["total"] == "500.50"
    future = client.post(
        f"{TREASURY}/offerings", json={"received_on": str(today + timedelta(days=3)), "fund_id": funds["Oferta"], "method": "pix", "amount": "1"}
    )
    assert future.status_code == 400


def test_who_sees_what(client, db):
    giving.ensure_funds(db)
    member(client, db)
    d = client.post(ME, json={"fund_id": fund_id(client), "amount": "100"}).json()
    # A member never sees the treasury.
    assert client.get(f"{TREASURY}/summary").status_code == 403
    # Fiscal council and pastors: totals only (note 10).
    for role in ("fiscal_council", "pastor"):
        account = make_account(db, f"{role}@exemplo.com", role.title(), roles=[(role, "church", None)])
        sign_in(client, db, account)
        summary = client.get(f"{TREASURY}/summary").json()
        assert summary["can_see_names"] is False and summary["waiting"] is None
        assert client.get(f"{TREASURY}/donations").status_code == 403
        assert client.post(f"{TREASURY}/donations/{d['id']}/confirm", json={"paid_on": str(date.today())}).status_code == 403
        assert client.get(f"{TREASURY}/donations.csv").status_code == 403
    # The senior pastor sees names and exports, but does not confirm.
    senior = make_account(db, "pp@exemplo.com", "Pastor Presidente", roles=[("senior_pastor", "church", None)])
    sign_in(client, db, senior)
    assert client.get(f"{TREASURY}/donations").json()[0]["person"]["name"] == "Maria Souza"
    assert client.post(f"{TREASURY}/donations/{d['id']}/confirm", json={"paid_on": str(date.today())}).status_code == 403
    # The treasury exports the month.
    treasurer(client, db)
    client.post(f"{TREASURY}/donations/{d['id']}/confirm", json={"paid_on": str(utcnow().astimezone(local_tz()).date())})
    text = client.get(f"{TREASURY}/donations.csv").content.decode("utf-8-sig")
    assert text.splitlines()[0].startswith("Recibo;Data do pagamento;Fundo;Valor") and "Maria Souza" in text and "100,00" in text


def test_member_only_sees_own_contributions(client, db):
    giving.ensure_funds(db)
    member(client, db)
    d = client.post(ME, json={"fund_id": fund_id(client), "amount": "100"}).json()
    member(client, db, "outro@exemplo.com", "Outro Membro")
    assert client.get(f"{ME}/{d['id']}").status_code == 404
    assert client.post(f"{ME}/{d['id']}/cancel").status_code == 404
