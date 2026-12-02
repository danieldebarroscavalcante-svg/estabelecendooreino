import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, bad_request, not_found
from app.core.time import utcnow
from app.modules.audit import service as audit
from app.modules.care import service as care
from app.modules.cells import service as cells
from app.modules.events import service as events
from app.modules.giving import service as giving
from app.modules.identity import service as identity
from app.modules.people import service as people
from app.modules.privacy.models import Consent, DataSubjectRequest, LegalAcceptance, LegalDocument
from app.modules.services import service as presence

LEGAL_DIR = Path(__file__).parent / "legal"
# LGPD art. 19, II: a complete answer within 15 days.
REQUEST_DEADLINE_DAYS = 15


@dataclass(frozen=True)
class Purpose:
    key: str
    label: str
    description: str
    legal_basis: str
    required: bool = False
    guardian_only: bool = False


PURPOSES: dict[str, Purpose] = {
    p.key: p
    for p in [
        Purpose(
            "participacao",
            "Participação na igreja",
            "Registrar minha participação: presença, MER HOME, ministérios, escalas e jornada. Esses dados revelam convicção religiosa.",
            "Consentimento específico e destacado (LGPD, art. 11, I)",
            required=True,
        ),
        Purpose(
            "comunicacao",
            "Avisos e comunicados",
            "Receber avisos da igreja por e-mail e notificação. Códigos de acesso e comprovantes chegam de qualquer forma.",
            "Consentimento (LGPD, art. 7º, I)",
        ),
        Purpose(
            "contato",
            "Contato da equipe",
            "Ser procurado pela equipe da igreja por telefone ou WhatsApp, para acolhimento e cuidado.",
            "Consentimento (LGPD, art. 7º, I)",
        ),
        Purpose(
            "localizacao",
            "Check-in por localização",
            "Usar a localização do celular só para confirmar presença no templo. A posição nunca é gravada.",
            "Consentimento específico e destacado (LGPD, art. 11, I)",
        ),
        Purpose(
            "imagem",
            "Uso de imagem",
            "Aparecer em fotos e transmissões da igreja.",
            "Consentimento (LGPD, art. 7º, I)",
        ),
        Purpose(
            "dados_crianca",
            "Dados da criança",
            "Cadastrar a criança, com saúde e restrições, para o MER KIDS e eventos.",
            "Consentimento do responsável (LGPD, art. 14, §1º)",
            guardian_only=True,
        ),
    ]
}


# ---------------------------------------------------------------- legal documents


def _legal_files() -> list[tuple[str, str, str, str]]:
    files = []
    for path in sorted(LEGAL_DIR.glob("*.md")):
        kind, version = path.stem.rsplit("-", 1)
        content = path.read_text(encoding="utf-8")
        title = content.splitlines()[0].lstrip("# ").strip()
        files.append((kind, version, title, content))
    return files


DRAFT_MARKER = "Rascunho para revisão jurídica"


def ensure_legal_documents(db: Session, *, production: bool = False) -> None:
    for kind, version, title, content in _legal_files():
        if production and DRAFT_MARKER in content:
            raise RuntimeError(f"{kind}-{version} ainda é rascunho. Publique a versão revisada pelo advogado antes da produção.")
        exists = db.scalar(select(LegalDocument.id).where(LegalDocument.kind == kind, LegalDocument.version == version))
        if exists is None:
            db.add(
                LegalDocument(
                    kind=kind,
                    version=version,
                    title=title,
                    content_md=content,
                    content_sha256=hashlib.sha256(content.encode()).hexdigest(),
                )
            )
    db.flush()


def _version_number(version: str) -> int:
    digits = "".join(ch for ch in version if ch.isdigit())
    return int(digits) if digits else 0


def current_documents(db: Session) -> list[LegalDocument]:
    """The version in force of each kind: the most recent publication, then the highest version
    (documents seeded together share the same publication time)."""
    latest: dict[str, LegalDocument] = {}
    for doc in db.scalars(select(LegalDocument)):
        best = latest.get(doc.kind)
        if best is None or (doc.published_at, _version_number(doc.version)) > (best.published_at, _version_number(best.version)):
            latest[doc.kind] = doc
    return [latest[kind] for kind in sorted(latest)]


def current_document(db: Session, kind: str) -> LegalDocument:
    for doc in current_documents(db):
        if doc.kind == kind:
            return doc
    raise not_found("Documento não encontrado.")


def pending_documents(db: Session, person_id: int) -> list[LegalDocument]:
    accepted = set(db.scalars(select(LegalAcceptance.document_id).where(LegalAcceptance.person_id == person_id)))
    return [doc for doc in current_documents(db) if doc.id not in accepted]


def accept_documents(db: Session, person_id: int, document_ids: list[int], *, ip: str | None, user_agent: str | None) -> None:
    current = {doc.id for doc in current_documents(db)}
    if not set(document_ids) <= current:
        raise bad_request("outdated_document", "Esse documento foi atualizado. Recarregue a página e leia a versão nova.")
    accepted = set(db.scalars(select(LegalAcceptance.document_id).where(LegalAcceptance.person_id == person_id)))
    for doc_id in set(document_ids) - accepted:
        db.add(LegalAcceptance(person_id=person_id, document_id=doc_id, ip=ip, user_agent=(user_agent or "")[:255]))
    db.flush()


# ---------------------------------------------------------------- consents


def active_consents(db: Session, person_id: int) -> dict[str, Consent]:
    rows = db.scalars(select(Consent).where(Consent.person_id == person_id, Consent.revoked_at.is_(None)))
    return {c.purpose: c for c in rows}


def set_consent(
    db: Session,
    *,
    person_id: int,
    purpose: str,
    granted: bool,
    given_by_person_id: int,
    actor_account_id: int | None,
    ip: str | None = None,
) -> None:
    info = PURPOSES.get(purpose)
    if info is None:
        raise bad_request("invalid_purpose", "Finalidade desconhecida.")
    if info.guardian_only and given_by_person_id == person_id:
        raise bad_request("guardian_required", "Esse consentimento é dado pelo responsável da criança.")
    if info.required and not granted:
        raise AppError(
            409,
            "required_consent",
            "Esse consentimento é necessário para usar o sistema. Para retirá-lo, peça a exclusão dos seus dados.",
        )
    current = active_consents(db, person_id).get(purpose)
    if granted and current is None:
        policy = next((d.version for d in current_documents(db) if d.kind == "privacidade"), None)
        db.add(Consent(person_id=person_id, purpose=purpose, legal_basis=info.legal_basis, given_by_person_id=given_by_person_id, policy_version=policy))
    elif not granted and current is not None:
        current.revoked_at = utcnow()
    else:
        return
    db.flush()
    audit.record(
        db,
        actor_account_id=actor_account_id,
        action="consent.grant" if granted else "consent.revoke",
        entity="person",
        entity_id=person_id,
        sensitivity="privacidade",
        ip=ip,
        details={"purpose": purpose},
    )


def validate_signup(db: Session, *, document_ids: list[int], consents: dict[str, bool]) -> None:
    """Check the terms and the required consent before anything is written."""
    if set(document_ids) != {doc.id for doc in current_documents(db)}:
        raise bad_request("terms_required", "Para continuar, aceite o termo de uso e a política de privacidade.")
    if not consents.get("participacao"):
        raise bad_request("required_consent", "Para usar o sistema, autorize o registro da sua participação na igreja.")


def record_signup(db: Session, *, person_id: int, document_ids: list[int], consents: dict[str, bool], ip: str | None, user_agent: str | None) -> None:
    validate_signup(db, document_ids=document_ids, consents=consents)
    accept_documents(db, person_id, document_ids, ip=ip, user_agent=user_agent)
    for purpose, granted in consents.items():
        if granted and purpose in PURPOSES and not PURPOSES[purpose].guardian_only:
            set_consent(db, person_id=person_id, purpose=purpose, granted=True, given_by_person_id=person_id, actor_account_id=None, ip=ip)


def missing_required_consents(db: Session, person_id: int) -> list[str]:
    active = active_consents(db, person_id)
    return [p.key for p in PURPOSES.values() if p.required and p.key not in active]


def guardian_consent_given(db: Session, child_person_id: int, guardian_person_id: int) -> bool:
    """Children's data may only be stored with the guardian's consent (LGPD art. 14). Used by the family flow."""
    consent = active_consents(db, child_person_id).get("dados_crianca")
    return consent is not None and consent.given_by_person_id == guardian_person_id


# ---------------------------------------------------------------- data subject requests


def privacy_export(db: Session, person_id: int) -> dict:
    consents = db.scalars(select(Consent).where(Consent.person_id == person_id).order_by(Consent.granted_at))
    acceptances = db.execute(
        select(LegalAcceptance, LegalDocument)
        .join(LegalDocument, LegalDocument.id == LegalAcceptance.document_id)
        .where(LegalAcceptance.person_id == person_id)
    ).all()
    requests = db.scalars(select(DataSubjectRequest).where(DataSubjectRequest.person_id == person_id).order_by(DataSubjectRequest.created_at))
    return {
        "consentimentos": [
            {
                "finalidade": PURPOSES[c.purpose].label if c.purpose in PURPOSES else c.purpose,
                "base_legal": c.legal_basis,
                "concedido_em": c.granted_at.isoformat(),
                "revogado_em": c.revoked_at.isoformat() if c.revoked_at else None,
            }
            for c in consents
        ],
        "documentos_aceitos": [{"documento": d.title, "versao": d.version, "aceito_em": a.accepted_at.isoformat()} for a, d in acceptances],
        "pedidos": [
            {"tipo": r.kind, "situacao": r.status, "aberto_em": r.created_at.isoformat(), "resolvido_em": r.resolved_at.isoformat() if r.resolved_at else None}
            for r in requests
        ],
    }


def create_request(db: Session, *, person_id: int, kind: str, details: str | None, actor_account_id: int, ip: str | None) -> DataSubjectRequest:
    if kind not in ("acesso", "correcao", "exclusao"):
        raise bad_request("invalid_kind", "Tipo de pedido inválido.")
    open_same = db.scalar(
        select(DataSubjectRequest.id).where(DataSubjectRequest.person_id == person_id, DataSubjectRequest.kind == kind, DataSubjectRequest.status == "aberto")
    )
    if open_same is not None:
        raise AppError(409, "request_open", "Você já tem um pedido desse tipo em andamento.")
    request = DataSubjectRequest(person_id=person_id, kind=kind, details=details, due_at=utcnow() + timedelta(days=REQUEST_DEADLINE_DAYS))
    db.add(request)
    db.flush()
    audit.record(
        db,
        actor_account_id=actor_account_id,
        action=f"privacy.request.{kind}",
        entity="data_subject_request",
        entity_id=request.id,
        sensitivity="privacidade",
        ip=ip,
    )
    return request


def list_requests(db: Session, status: str | None = None) -> list[DataSubjectRequest]:
    stmt = select(DataSubjectRequest).order_by(DataSubjectRequest.due_at)
    if status:
        stmt = stmt.where(DataSubjectRequest.status == status)
    return list(db.scalars(stmt))


def resolve_request(
    db: Session, *, request_id: int, approve: bool, note: str | None, actor_account_id: int, actor_roles: list[str], ip: str | None
) -> DataSubjectRequest:
    request = db.get(DataSubjectRequest, request_id)
    if request is None:
        raise not_found("Pedido não encontrado.")
    if request.status != "aberto":
        raise AppError(409, "request_closed", "Esse pedido já foi resolvido.")
    if request.kind == "exclusao" and "senior_pastor" not in actor_roles:
        raise AppError(403, "forbidden", "Só o pastor presidente aprova a exclusão de dados.")
    if approve and request.kind == "exclusao":
        person = people.get_person(db, request.person_id)
        assert person is not None
        people.anonymize(db, person)
        identity.deactivate_person_account(db, person.id)
        for consent in active_consents(db, person.id).values():
            consent.revoked_at = utcnow()
    request.status = "concluido" if approve else "recusado"
    request.resolved_at = utcnow()
    request.resolved_by_account_id = actor_account_id
    request.resolution_note = note
    audit.record(
        db,
        actor_account_id=actor_account_id,
        action=f"privacy.request.{'approve' if approve else 'reject'}",
        entity="data_subject_request",
        entity_id=request.id,
        sensitivity="privacidade",
        ip=ip,
        details={"kind": request.kind},
    )
    return request


def reassign_person(db: Session, source_person_id: int, target_person_id: int) -> None:
    """Move consents, acceptances and requests when two registrations of the same person are joined."""
    for consent in db.scalars(select(Consent).where(Consent.person_id == source_person_id)):
        consent.person_id = target_person_id
    for consent in db.scalars(select(Consent).where(Consent.given_by_person_id == source_person_id)):
        consent.given_by_person_id = target_person_id
    accepted = set(db.scalars(select(LegalAcceptance.document_id).where(LegalAcceptance.person_id == target_person_id)))
    for acceptance in db.scalars(select(LegalAcceptance).where(LegalAcceptance.person_id == source_person_id)):
        if acceptance.document_id in accepted:
            db.delete(acceptance)
        else:
            acceptance.person_id = target_person_id
    for request in db.scalars(select(DataSubjectRequest).where(DataSubjectRequest.person_id == source_person_id)):
        request.person_id = target_person_id
    db.flush()


# --- data retention (12 months) ---------------------------------------------------------------

RETENTION_MONTHS = 12


def purge_expired(db: Session, now: datetime | None = None) -> dict[str, int]:
    """Erase, after 12 months without contact, visitors who never joined and event registrations of outsiders.

    A person stays when anything still ties them to the church: an account, group, journey, donation (kept for
    the tax period), recent presence, event or contact. Each erasure is audited without personal data.
    """
    cutoff = (now or utcnow()) - timedelta(days=30 * RETENTION_MONTHS)
    candidates = people.retention_candidates(db, cutoff)
    active = (
        presence.attendees_since(db, cutoff)
        | cells.people_active_since(db, cutoff)
        | care.people_active_since(db, cutoff)
        | events.people_active_since(db, cutoff)
        | giving.donor_ids(db)
        | identity.person_ids_with_account(db)
    )
    erased = 0
    for person_id in sorted(candidates - active):
        person = people.get_person(db, person_id)
        if person is None:
            continue
        people.anonymize(db, person)
        audit.record(db, actor_account_id=None, action="privacy.retention.person", entity="person", entity_id=person_id, sensitivity="privacidade")
        erased += 1
    keep = people.member_ids(db) | identity.person_ids_with_account(db)
    registrations = events.purge_old_registrations(db, cutoff, keep)
    if registrations:
        audit.record(
            db,
            actor_account_id=None,
            action="privacy.retention.registrations",
            entity="event_order",
            sensitivity="privacidade",
            details={"count": registrations},
        )
    return {"people": erased, "registrations": registrations}
