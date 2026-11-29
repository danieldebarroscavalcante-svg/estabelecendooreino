import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.modules.audit import service as audit
from tests.conftest import make_account, sign_in


def test_audit_log_rejects_update_and_delete(db):
    entry = audit.record(db, actor_account_id=None, action="teste", entity="person", entity_id=1)
    db.flush()
    for statement in (f"update audit_log set action = 'alterado' where id = {entry.id}", f"delete from audit_log where id = {entry.id}", "truncate audit_log"):
        nested = db.begin_nested()
        with pytest.raises(DBAPIError, match="só aceita inserção"):
            db.execute(text(statement))
        nested.rollback()


def test_audit_never_keeps_secrets(db):
    entry = audit.record(db, actor_account_id=None, action="teste", entity="x", details={"code": "123456", "lat": -23.5, "ok": 1})
    assert entry.details == {"code": "[removido]", "lat": "[removido]", "ok": 1}


def test_fiscal_council_sees_only_the_financial_trail(client, db):
    audit.record(db, actor_account_id=None, action="lancamento", entity="financial_entry", sensitivity="financeiro")
    audit.record(db, actor_account_id=None, action="acesso", entity="person", sensitivity="pastoral")
    council = make_account(db, "cf@exemplo.com", roles=[("fiscal_council", "church", None)])
    sign_in(client, db, council)
    assert {e["sensitivity"] for e in client.get("/api/v1/audit").json()} == {"financeiro"}


def test_senior_pastor_sees_everything_and_members_nothing(client, db):
    audit.record(db, actor_account_id=None, action="acesso", entity="person", sensitivity="pastoral")
    pastor = make_account(db, "pp-audit@exemplo.com", roles=[("senior_pastor", "church", None)])
    sign_in(client, db, pastor)
    assert "pastoral" in {e["sensitivity"] for e in client.get("/api/v1/audit").json()}
    member = make_account(db, "m-audit@exemplo.com")
    sign_in(client, db, member)
    assert client.get("/api/v1/audit").status_code == 403
