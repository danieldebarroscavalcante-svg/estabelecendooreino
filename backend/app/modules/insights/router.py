"""Health dashboard (F1-40), from the matrix row "Painel de saúde"."""

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import forbidden
from app.modules.access.deps import require
from app.modules.access.service import AccessContext
from app.modules.insights import service as insights

router = APIRouter(prefix="/insights", tags=["painel de saúde"])


@router.get("/health")
def health(db: Session = Depends(get_db), ctx: AccessContext = Depends(require(insights.PERMISSION))) -> dict:
    return insights.health(db, ctx)


@router.get("/health/people")
def health_people(
    kind: Literal["members", "attendance", "retained", "lost", "step_done", "step_pending"],
    weeks: int = Query(12, ge=1, le=52),
    step_id: str | None = None,
    db: Session = Depends(get_db),
    ctx: AccessContext = Depends(require(insights.PERMISSION)),
) -> dict:
    if insights.reach(db, ctx).aggregate_only:
        raise forbidden("Seu acesso mostra só os totais, sem os nomes das pessoas.")
    return {"people": insights.people_for(db, ctx, kind, weeks, step_id)}


@router.get("/health/cells")
def health_cells(
    status: Literal["ativa", "multiplicando", "pausada"], db: Session = Depends(get_db), ctx: AccessContext = Depends(require(insights.PERMISSION))
) -> dict:
    if insights.reach(db, ctx).aggregate_only:
        raise forbidden("Seu acesso mostra só os totais, sem os detalhes.")
    return {"cells": insights.cells_for(db, ctx, status)}
