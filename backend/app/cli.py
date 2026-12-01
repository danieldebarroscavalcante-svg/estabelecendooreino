"""Operations from the command line.

python -m app.cli seed
python -m app.cli bootstrap-admin --email pastor@exemplo.com --name "Nome do pastor"
"""

import argparse
import sys

from app.core.config import get_settings
from app.core.db import new_session
from app.modules.access import service as access
from app.modules.care import service as care
from app.modules.church import service as church
from app.modules.events.migration import MigrationError, migrate
from app.modules.giving import service as giving
from app.modules.identity import service as identity
from app.modules.identity.models import UserAccount
from app.modules.ministries import service as ministries
from app.modules.outbox import service as outbox
from app.modules.people import service as people
from app.modules.privacy import service as privacy
from app.modules.services import service as services


def seed() -> None:
    """Base data of a new installation. Safe to run again: only creates what is missing."""
    with new_session() as db:
        people.ensure_statuses(db)
        access.ensure_roles(db)
        church.ensure_church(db)
        privacy.ensure_legal_documents(db, production=get_settings().is_production)
        services.ensure_templates(db)
        care.ensure_default_track(db)
        ministries.ensure_ministries(db)
        giving.ensure_funds(db)
        services.generate(db)
        db.commit()
    print("Dados base conferidos.")


def bootstrap_admin(email: str, name: str) -> None:
    """Create the first senior pastor. Refuses if one already exists."""
    with new_session() as db:
        if access.has_active_senior_pastor(db):
            sys.exit("Já existe um pastor presidente ativo. Atribua novos papéis pelo painel.")
        email = identity.normalize_email(email)
        account = identity.get_account_by_email(db, email)
        if account is None:
            person = people.create_person(db, full_name=name, email=email, status_key="membro")
            account = UserAccount(person_id=person.id, email=email)
            db.add(account)
            db.flush()
        access.bootstrap_senior_pastor(db, account.id)
        church.set_dpo(db, account.person_id)
        db.commit()
    print(f"Pastor presidente criado: {email}. No primeiro acesso, o sistema pede a verificação em duas etapas.")


DEMO_PEOPLE = [
    # e-mail, nome, situação, papel
    ("pastor.demo@exemplo.com", "Pastor Demo", "membro", "senior_pastor"),
    ("secretaria.demo@exemplo.com", "Ana Demo", "membro", "secretary"),
    ("admin.demo@exemplo.com", "Carlos Demo", "membro", "tech_admin"),
    ("membro.demo@exemplo.com", "Bruna Demo", "membro", None),
    ("visitante.demo@exemplo.com", "Diego Demo", "visitante", None),
]


def seed_demo() -> None:
    """Fictitious people for local development. Refuses to run anywhere else."""
    if get_settings().environment != "development":
        sys.exit("seed-demo só roda em desenvolvimento.")
    from app.modules.access.models import Role, RoleAssignment

    with new_session() as db:
        for email, name, status, role_key in DEMO_PEOPLE:
            if identity.get_account_by_email(db, email) is not None:
                continue
            person = people.create_person(db, full_name=name, email=email, status_key=status)
            account = UserAccount(person_id=person.id, email=email)
            db.add(account)
            db.flush()
            privacy.accept_documents(db, person.id, [d.id for d in privacy.current_documents(db)], ip=None, user_agent=None)
            privacy.set_consent(db, person_id=person.id, purpose="participacao", granted=True, given_by_person_id=person.id, actor_account_id=None)
            if role_key:
                role = db.query(Role).filter_by(key=role_key).one()
                db.add(RoleAssignment(account_id=account.id, role_id=role.id, scope_type="church", status="active"))
        db.commit()
    print("Pessoas fictícias criadas. Entre com, por exemplo, pastor.demo@exemplo.com; o código aparece no log do worker.")


def migrate_eventmer(source: str, actor_email: str, commit: bool) -> None:
    """F1-29: copy EVENTMER into the system. Without --commit it only rehearses and rolls back."""
    with new_session() as db:
        account = identity.get_account_by_email(db, actor_email)
        if account is None:
            raise SystemExit(f"Conta {actor_email} não encontrada: use o e-mail de quem conduz a migração.")
        ctx = access.build_context(db, account_id=account.id, person_id=account.person_id, is_member=True, mfa_verified=True, legal_pending=False)
        try:
            report = migrate(db, source, ctx)
        except MigrationError as exc:
            db.rollback()
            print(exc)
            raise SystemExit("A conferência não bateu. Nada foi gravado.") from exc
        print("\n".join(report.lines()))
        if commit:
            outbox.commit(db)
            print("Gravado.")
        else:
            db.rollback()
            print("Ensaio: nada foi gravado. Rode de novo com --commit para gravar.")


def vapid_keys() -> None:
    """Print a new key pair for Web Push. The private key goes only to app.env on the VPS."""
    import base64

    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    key = ec.generate_private_key(ec.SECP256R1())
    private = base64.urlsafe_b64encode(key.private_numbers().private_value.to_bytes(32, "big")).decode().rstrip("=")
    public = key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    print(f"MER_VAPID_PUBLIC_KEY={base64.urlsafe_b64encode(public).decode().rstrip('=')}")
    print(f"MER_VAPID_PRIVATE_KEY={private}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("seed", help="cria os dados base que faltarem")
    boot = sub.add_parser("bootstrap-admin", help="cria o primeiro pastor presidente")
    boot.add_argument("--email", required=True)
    boot.add_argument("--name", required=True)
    sub.add_parser("seed-demo", help="cria pessoas fictícias (só em desenvolvimento)")
    sub.add_parser("vapid-keys", help="gera as chaves do Web Push (a privada vai só para o app.env)")
    mig = sub.add_parser("migrate-eventmer", help="copia os eventos do EVENTMER (MySQL) e confere as contagens")
    mig.add_argument("--source", required=True, help="mysql+pymysql://usuario:senha@host:porta/banco")
    mig.add_argument("--actor", required=True, help="e-mail de quem conduz a migração (fica na auditoria)")
    mig.add_argument("--commit", action="store_true", help="grava; sem isso é só ensaio")
    args = parser.parse_args(argv)
    if args.command == "seed":
        seed()
    elif args.command == "bootstrap-admin":
        bootstrap_admin(args.email, args.name)
    elif args.command == "seed-demo":
        seed_demo()
    elif args.command == "vapid-keys":
        vapid_keys()
    elif args.command == "migrate-eventmer":
        migrate_eventmer(args.source, args.actor, args.commit)


if __name__ == "__main__":
    main()
