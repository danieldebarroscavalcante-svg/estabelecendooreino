from sqlalchemy import select

from app.modules.audit.models import AuditLog
from tests.conftest import make_account, sign_in


def assign(client, account, role, scope_type="church", scope_id=None):
    return client.post("/api/v1/access/assignments", json={"account_id": str(account.public_id), "role": role, "scope_type": scope_type, "scope_id": scope_id})


def test_tech_admin_assigns_regular_roles_right_away(client, db):
    admin = make_account(db, "admin@exemplo.com", roles=[("tech_admin", "church", None)])
    target = make_account(db, "sec@exemplo.com")
    sign_in(client, db, admin)
    response = assign(client, target, "secretary")
    assert response.status_code == 201
    assert response.json()["status"] == "active"
    assert db.scalar(select(AuditLog).where(AuditLog.action == "role.assign")) is not None


def test_sensitive_role_waits_for_the_senior_pastor(client, db):
    admin = make_account(db, "admin2@exemplo.com", roles=[("tech_admin", "church", None)])
    pastor = make_account(db, "presidente@exemplo.com", roles=[("senior_pastor", "church", None)])
    target = make_account(db, "tes@exemplo.com")
    sign_in(client, db, admin)
    created = assign(client, target, "treasurer").json()
    assert created["status"] == "pending"
    # The technical admin cannot approve it.
    assert client.post(f"/api/v1/access/assignments/{created['id']}/approve").status_code == 403

    sign_in(client, db, pastor)
    approved = client.post(f"/api/v1/access/assignments/{created['id']}/approve")
    assert approved.json()["status"] == "active"


def test_tech_admin_cannot_give_themselves_pastoral_access(client, db):
    admin = make_account(db, "admin3@exemplo.com", roles=[("tech_admin", "church", None)])
    sign_in(client, db, admin)
    created = assign(client, admin, "pastor").json()
    assert created["status"] == "pending"
    me = client.get("/api/v1/me").json()
    assert "pastor" not in me["roles"]
    assert "pastoral_care.read" not in me["permissions"]


def test_nobody_approves_a_role_for_themselves(client, db):
    pastor = make_account(db, "pp@exemplo.com", roles=[("senior_pastor", "church", None)])
    sign_in(client, db, pastor)
    created = assign(client, pastor, "treasurer").json()
    assert created["status"] == "pending"
    response = client.post(f"/api/v1/access/assignments/{created['id']}/approve")
    assert response.status_code == 403


def test_senior_pastor_assigns_sensitive_role_to_someone_else_directly(client, db):
    pastor = make_account(db, "pp2@exemplo.com", roles=[("senior_pastor", "church", None)])
    target = make_account(db, "conselho@exemplo.com")
    sign_in(client, db, pastor)
    assert assign(client, target, "fiscal_council").json()["status"] == "active"


def test_scope_must_fit_the_role(client, db):
    admin = make_account(db, "admin4@exemplo.com", roles=[("tech_admin", "church", None)])
    target = make_account(db, "lider@exemplo.com")
    sign_in(client, db, admin)
    assert assign(client, target, "cell_leader").json()["detail"]["code"] == "invalid_scope"
    assert assign(client, target, "secretary", "cell", 3).json()["detail"]["code"] == "invalid_scope"
    assert assign(client, target, "member").json()["detail"]["code"] == "invalid_role"
    assert assign(client, target, "cell_leader", "cell", 3).status_code == 201
    assert assign(client, target, "cell_leader", "cell", 3).status_code == 409


def test_members_cannot_manage_roles(client, db):
    member = make_account(db, "membro@exemplo.com")
    sign_in(client, db, member)
    assert client.get("/api/v1/access/catalog").status_code == 403
    assert assign(client, member, "secretary").status_code == 403


def test_revoking_sensitive_roles_needs_the_senior_pastor(client, db):
    pastor = make_account(db, "pp3@exemplo.com", roles=[("senior_pastor", "church", None)])
    admin = make_account(db, "admin5@exemplo.com", roles=[("tech_admin", "church", None)])
    target = make_account(db, "pastor2@exemplo.com")
    sign_in(client, db, pastor)
    created = assign(client, target, "pastor").json()
    sign_in(client, db, admin)
    assert client.delete(f"/api/v1/access/assignments/{created['id']}").status_code == 403
    sign_in(client, db, pastor)
    assert client.delete(f"/api/v1/access/assignments/{created['id']}").json()["status"] == "revoked"


def test_catalog_lists_roles_and_matrix(client, db):
    admin = make_account(db, "admin6@exemplo.com", roles=[("tech_admin", "church", None)])
    sign_in(client, db, admin)
    data = client.get("/api/v1/access/catalog").json()
    assert len(data["matrix"]) == 34
    assert data["columns"][0] == "visitor"
    found = client.get("/api/v1/access/accounts", params={"q": "admin6"}).json()
    assert found[0]["email"] == "admin6@exemplo.com"


def test_nobody_removes_their_own_sensitive_role_nor_the_last_senior_pastor(client, db):
    pastor = make_account(db, "unico-pp@exemplo.com", roles=[("senior_pastor", "church", None)])
    sign_in(client, db, pastor)
    own = next(a for a in client.get("/api/v1/access/assignments").json() if a["role"] == "senior_pastor")
    response = client.delete(f"/api/v1/access/assignments/{own['id']}")
    assert response.status_code == 403
    second = make_account(db, "segundo-pp@exemplo.com", roles=[("senior_pastor", "church", None)])
    sign_in(client, db, second)
    assert client.delete(f"/api/v1/access/assignments/{own['id']}").json()["status"] == "revoked"
    remaining = next(a for a in client.get("/api/v1/access/assignments").json() if a["role"] == "senior_pastor" and a["status"] == "active")
    sign_in(client, db, pastor)  # no longer senior pastor: cannot remove sensitive roles at all
    assert client.delete(f"/api/v1/access/assignments/{remaining['id']}").status_code in (403, 428)
