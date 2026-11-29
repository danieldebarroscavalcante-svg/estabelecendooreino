import os
import re
from pathlib import Path

os.environ["MER_ENVIRONMENT"] = "test"
os.environ["MER_DATABASE_URL"] = os.environ.get("MER_TEST_DATABASE_URL", "postgresql+psycopg://mer:mer@127.0.0.1:5432/mer_test")
os.environ["MER_EMAIL_BACKEND"] = "memory"
os.environ["MER_RATELIMIT_BACKEND"] = "memory"
os.environ["MER_PUBLIC_URL"] = "http://testserver"

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.email import memory_sender
from app.core.ratelimit import memory_counter
from app.modules.access import service as access
from app.modules.church import service as church
from app.modules.identity import service as identity
from app.modules.identity.models import UserAccount
from app.modules.outbox import service as outbox
from app.modules.people import service as people
from app.modules.privacy import service as privacy

BACKEND = Path(__file__).resolve().parents[1]
# How the test client stores cookies for http://testserver.
COOKIE_DOMAIN = "testserver.local"


@pytest.fixture(scope="session")
def engine():
    eng = create_engine(os.environ["MER_DATABASE_URL"])
    with eng.begin() as conn:
        conn.execute(text("drop schema if exists public cascade"))
        conn.execute(text("create schema public"))
    config = Config(str(BACKEND / "alembic.ini"))
    command.upgrade(config, "head")
    with Session(eng) as db:
        people.ensure_statuses(db)
        access.ensure_roles(db)
        church.ensure_church(db)
        privacy.ensure_legal_documents(db)
        db.commit()
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine):
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False)
    yield session
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client(db):
    from app.main import app

    app.dependency_overrides[get_db] = lambda: db
    outbox.set_dispatch_hook(lambda session, ids: outbox.process_ids(session, ids))
    memory_sender.sent.clear()
    memory_counter.clear()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    outbox.set_dispatch_hook(None)


def last_code(email: str) -> str:
    message = next(m for m in reversed(memory_sender.sent) if m.to == email)
    return re.match(r"(\d{6}) é seu código", message.subject).group(1)


def last_link_token(email: str) -> str:
    message = next(m for m in reversed(memory_sender.sent) if m.to == email)
    return re.search(r"/entrar/link#([\w-]+)", message.text).group(1)


def make_account(
    db: Session, email: str, name: str = "Pessoa Teste", *, status: str = "membro", roles: list[tuple[str, str, int | None]] = (), accept_terms: bool = True
) -> UserAccount:
    """Create a person with an account and active role assignments, bypassing the approval flow."""
    person = people.create_person(db, full_name=name, email=email, status_key=status)
    account = UserAccount(person_id=person.id, email=email)
    db.add(account)
    db.flush()
    for role_key, scope_type, scope_id in roles:
        assignment = access.bootstrap_senior_pastor(db, account.id) if role_key == "senior_pastor" else None
        if assignment is None:
            from app.modules.access.models import Role, RoleAssignment

            role = db.query(Role).filter_by(key=role_key).one()
            db.add(RoleAssignment(account_id=account.id, role_id=role.id, scope_type=scope_type, scope_id=scope_id, status="active"))
    if accept_terms:
        privacy.accept_documents(db, person.id, [d.id for d in privacy.current_documents(db)], ip=None, user_agent=None)
        privacy.set_consent(db, person_id=person.id, purpose="participacao", granted=True, given_by_person_id=person.id, actor_account_id=None)
    db.flush()
    return account


def sign_in(client: TestClient, db: Session, account: UserAccount, *, mfa: bool = True) -> None:
    """Put session cookies on the client as if the account had just signed in."""
    access_token, refresh = identity.start_session(db, account, mfa_verified=mfa, user_agent="pytest", ip=None)
    db.flush()
    client.cookies.clear()
    client.cookies.set("mer_at", access_token, domain=COOKIE_DOMAIN)
    client.cookies.set("mer_rt", refresh, domain=COOKIE_DOMAIN, path="/api/v1/auth")
