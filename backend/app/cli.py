"""Operations from the command line.

python -m app.cli seed
python -m app.cli bootstrap-admin --email pastor@exemplo.com --name "Nome do pastor"
"""

import argparse
import sys

from app.core.config import get_settings
from app.core.db import new_session
from app.modules.access import service as access
from app.modules.church import service as church
from app.modules.identity import service as identity
from app.modules.identity.models import UserAccount
from app.modules.people import service as people
from app.modules.privacy import service as privacy


def seed() -> None:
    """Base data of a new installation. Safe to run again: only creates what is missing."""
    with new_session() as db:
        people.ensure_statuses(db)
        access.ensure_roles(db)
        church.ensure_church(db)
        privacy.ensure_legal_documents(db, production=get_settings().is_production)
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


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("seed", help="cria os dados base que faltarem")
    boot = sub.add_parser("bootstrap-admin", help="cria o primeiro pastor presidente")
    boot.add_argument("--email", required=True)
    boot.add_argument("--name", required=True)
    args = parser.parse_args(argv)
    if args.command == "seed":
        seed()
    elif args.command == "bootstrap-admin":
        bootstrap_admin(args.email, args.name)


if __name__ == "__main__":
    main()
