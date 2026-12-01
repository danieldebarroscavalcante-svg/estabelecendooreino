from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.logging import configure_logging
from app.modules.access.router import router as access_router
from app.modules.audit.router import router as audit_router
from app.modules.care.router import router as care_router
from app.modules.cells.router import me_router as cells_me_router
from app.modules.cells.router import public_router as cells_public_router
from app.modules.cells.router import router as cells_router
from app.modules.church.router import router as church_router
from app.modules.content.router import me_router as content_me_router
from app.modules.content.router import router as content_router
from app.modules.events.router import public_router as events_public_router
from app.modules.events.router import reception_router as events_reception_router
from app.modules.events.router import router as events_router
from app.modules.giving.router import me_router as giving_me_router
from app.modules.giving.router import router as giving_router
from app.modules.identity.router import me_router
from app.modules.identity.router import router as auth_router
from app.modules.insights.router import router as insights_router
from app.modules.ministries.router import me_router as ministries_me_router
from app.modules.ministries.router import router as ministries_router
from app.modules.notifications import service as notifications
from app.modules.notifications.router import me_router as notifications_me_router
from app.modules.notifications.router import router as announcements_router
from app.modules.people.router import me_router as people_me_router
from app.modules.people.router import public_router as people_public_router
from app.modules.people.router import router as people_router
from app.modules.privacy.router import public_router as legal_router
from app.modules.privacy.router import router as privacy_router
from app.modules.schedules.router import me_router as schedules_me_router
from app.modules.schedules.router import router as schedules_router
from app.modules.services.router import cards_router
from app.modules.services.router import me_router as services_me_router
from app.modules.services.router import router as services_router
from app.modules.site.router import router as site_router

API_PREFIX = "/api/v1"
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
    "Cache-Control": "no-store",
}


def _origin(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}"


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging()
    notifications.install_suppression()
    if settings.sentry_dsn:
        import sentry_sdk

        sentry_sdk.init(dsn=settings.sentry_dsn, environment=settings.environment, send_default_pii=False)

    app = FastAPI(
        title="MER · API",
        version="0.1.0",
        docs_url=f"{API_PREFIX}/docs" if not settings.is_production else None,
        openapi_url=f"{API_PREFIX}/openapi.json",
    )

    @app.middleware("http")
    async def same_origin_and_headers(request: Request, call_next):
        # SameSite=Lax cookies already block cross-site POSTs; the Origin check is a second barrier.
        origin = request.headers.get("origin")
        if request.method in UNSAFE_METHODS and origin and origin != _origin(settings.public_url):
            return JSONResponse({"detail": {"code": "bad_origin", "message": "Origem não permitida."}}, status_code=403)
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if settings.cookie_secure:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response

    @app.get(f"{API_PREFIX}/health", tags=["saúde"])
    def health() -> dict:
        return {"status": "ok", "environment": settings.environment}

    @app.get(f"{API_PREFIX}/health/db", tags=["saúde"])
    def health_db(db: Session = Depends(get_db)) -> dict:
        db.execute(text("select 1"))
        return {"status": "ok"}

    for router in (
        auth_router,
        me_router,
        people_router,
        people_me_router,
        people_public_router,
        services_router,
        services_me_router,
        cards_router,
        cells_router,
        cells_public_router,
        cells_me_router,
        care_router,
        ministries_router,
        ministries_me_router,
        schedules_router,
        schedules_me_router,
        events_router,
        events_public_router,
        events_reception_router,
        giving_router,
        giving_me_router,
        announcements_router,
        content_router,
        content_me_router,
        insights_router,
        site_router,
        notifications_me_router,
        access_router,
        audit_router,
        legal_router,
        privacy_router,
        church_router,
    ):
        app.include_router(router, prefix=API_PREFIX)

    if settings.environment != "test":
        from app.modules.outbox import service as outbox
        from app.workers.tasks import dispatch_after_commit

        outbox.set_dispatch_hook(dispatch_after_commit)
    return app


app = create_app()
