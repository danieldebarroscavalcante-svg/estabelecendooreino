"""Health dashboard: numbers, trends, reach by role and the people behind each number (M7: F1-40)."""

from datetime import time, timedelta

from app.core.time import utcnow
from app.modules.care import service as care
from app.modules.cells import service as cells
from app.modules.church import service as church
from app.modules.people import service as people
from app.modules.services.models import Attendance, Service
from tests.conftest import make_account, sign_in


def service_at(db, days_ago, name="Culto de Domingo"):
    start = utcnow() - timedelta(days=days_ago)
    service = Service(site_id=church.primary_site(db).id, name=name, starts_at=start, ends_at=start + timedelta(hours=2), takes_attendance=True)
    db.add(service)
    db.flush()
    return service


def attend(db, person, service):
    db.add(Attendance(person_id=person.id, context_type="service", context_id=service.id, source="manual", recorded_at=service.starts_at))
    db.flush()


def world(db):
    """Two members and two visitors who first came 100 days ago; one visitor returned within 90 days."""
    care.ensure_default_track(db)
    ana = people.create_person(db, full_name="Ana Membro", email=None, status_key="membro")
    bia = people.create_person(db, full_name="Bia Membro", email=None, status_key="membro")
    vera = people.create_person(db, full_name="Vera Visitante", email=None)
    vitor = people.create_person(db, full_name="Vitor Visitante", email=None)
    old, back, recent = service_at(db, 100), service_at(db, 60), service_at(db, 3)
    for person in (vera, vitor):
        attend(db, person, old)
    attend(db, vera, back)
    attend(db, ana, recent)
    attend(db, bia, recent)
    cell = cells.save_cell(db, {"name": "Família Souza", "meeting_weekday": 3, "meeting_time": time(20, 0)})
    cells.save_cell(db, {"name": "Família Lima", "meeting_weekday": 1, "meeting_time": time(20, 0), "status": "pausada"})
    cells.add_member(db, cell, ana)
    db.flush()
    return cell, ana, bia, vera, vitor


def test_secretary_sees_numbers_and_the_people_behind_them(client, db):
    world(db)
    secretary = make_account(db, "sec@exemplo.com", "Secretaria", roles=[("secretary", "church", None)])
    sign_in(client, db, secretary)
    data = client.get("/api/v1/insights/health").json()
    assert data["aggregate_only"] is False
    assert data["members"]["active"] >= 3  # Ana, Bia and the secretary
    assert data["attendance"]["4w"]["services"] == 1 and data["attendance"]["4w"]["average"] == 2.0
    assert data["retention"]["12w"] == {"visitors": 2, "returned": 1, "rate": 50.0, "previous": None, "delta": None}
    assert data["cells"] == {"ativa": 1, "multiplicando": 0, "pausada": 1, "total": 2}
    assert data["journey"]["track"] == "Conexão" and len(data["journey"]["all"]) == 7

    lost = client.get("/api/v1/insights/health/people?kind=lost&weeks=12").json()["people"]
    assert [p["name"] for p in lost] == ["Vitor Visitante"]
    retained = client.get("/api/v1/insights/health/people?kind=retained").json()["people"]
    assert [p["name"] for p in retained] == ["Vera Visitante"]
    present = client.get("/api/v1/insights/health/people?kind=attendance&weeks=4").json()["people"]
    assert sorted(p["name"] for p in present) == ["Ana Membro", "Bia Membro"]
    paused = client.get("/api/v1/insights/health/cells?status=pausada").json()["cells"]
    assert [c["name"] for c in paused] == ["Família Lima"]


def test_cell_leader_only_counts_their_own_cell(client, db):
    cell = world(db)[0]
    leader = make_account(db, "lider@exemplo.com", "Líder Souza", roles=[("cell_leader", "cell", cell.id)])
    cells.add_member(db, cell, people.get_person(db, leader.person_id))
    sign_in(client, db, leader)
    data = client.get("/api/v1/insights/health").json()
    assert data["cells"]["total"] == 1
    assert data["attendance"]["4w"]["average"] == 1.0  # only Ana is in the cell
    names = [p["name"] for p in client.get("/api/v1/insights/health/people?kind=members").json()["people"]]
    assert "Bia Membro" not in names and "Ana Membro" in names


def test_treasurer_sees_totals_but_never_names(client, db):
    world(db)
    treasurer = make_account(db, "tes@exemplo.com", "Tesoureira", roles=[("treasurer", "church", None)])
    sign_in(client, db, treasurer)
    data = client.get("/api/v1/insights/health").json()
    assert data["aggregate_only"] is True and data["cells"]["total"] == 2
    assert client.get("/api/v1/insights/health/people?kind=members").status_code == 403
    assert client.get("/api/v1/insights/health/cells?status=ativa").status_code == 403


def test_members_and_visitors_cannot_open_the_dashboard(client, db):
    world(db)
    for email, status in (("mem@exemplo.com", "membro"), ("vis@exemplo.com", "visitante")):
        sign_in(client, db, make_account(db, email, "Alguém", status=status))
        assert client.get("/api/v1/insights/health").status_code == 403
