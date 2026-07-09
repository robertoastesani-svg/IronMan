"""
IronMan Training Manager – Entry point principale.

Avvio sviluppo:
    uvicorn main:app --reload --host 0.0.0.0 --port 8000

Avvio produzione (Gunicorn + Uvicorn workers):
    gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
"""

import logging
import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import PROJECT_ROOT, settings
from app.database import AsyncSessionLocal, init_db

# CWD = root del progetto: tutti i percorsi relativi (templates, static, DB)
# funzionano identici da qualsiasi PC/directory venga lanciata l'app.
os.chdir(PROJECT_ROOT)

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.DEBUG if settings.is_development else logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s – %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


# ── Lifespan ──────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Startup: importa tutti i modelli, inizializza lo schema DB (solo in dev).
    Shutdown: punto di estensione per chiudere connessioni esterne.
    """
    import app.models  # noqa: F401 – registra tutti i modelli nel metadata di Base

    logger.info("Avvio %s [env=%s]", settings.app_name, settings.app_env)

    if settings.is_development:
        await init_db()
        logger.info("Schema DB inizializzato.")

    yield

    logger.info("Chiusura %s.", settings.app_name)


# ── FastAPI app ───────────────────────────────────────────────────────────────
app = FastAPI(
    title=settings.app_name,
    description=(
        "Sistema di gestione allenamento per atleti endurance. "
        "Calcola TSS, CTL, ATL e TSB per ottimizzare la pianificazione "
        "verso la gara obiettivo (Ironman 70.3/Full, marathon, granfondo)."
    ),
    version="0.2.0",
    docs_url="/api/docs" if settings.is_development else None,
    redoc_url="/api/redoc" if settings.is_development else None,
    lifespan=lifespan,
)

# ── File statici ──────────────────────────────────────────────────────────────
app.mount("/static", StaticFiles(directory="app/static"), name="static")

# ── Router ────────────────────────────────────────────────────────────────────
from app.routers import (  # noqa: E402
    activities, ai_coach, auth, clienti, dashboard, diary, esercizi_pt,
    exercises, fitness_bridge, misurazioni_pt, nutrition, programs, stats,
    users, workout_pt,
)

app.include_router(auth.router)
app.include_router(dashboard.router, tags=["Dashboard"])
app.include_router(activities.router)
app.include_router(users.router)
app.include_router(fitness_bridge.router)
app.include_router(ai_coach.router)
app.include_router(programs.router)
app.include_router(exercises.router)
app.include_router(stats.router)
app.include_router(diary.router)
app.include_router(nutrition.router)
# ── FitManager PT (fusione) ────────────────────────────────────────────────────
app.include_router(clienti.router)
app.include_router(esercizi_pt.router)
app.include_router(workout_pt.router)
app.include_router(misurazioni_pt.router)


# ── 401 → redirect a /auth/login per le pagine HTML ───────────────────────────
@app.exception_handler(StarletteHTTPException)
async def auth_redirect_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 401 and not request.url.path.startswith("/api"):
        return RedirectResponse(
            url=f"/auth/login?next={request.url.path}", status_code=302
        )
    return await http_exception_handler(request, exc)


# ── Redirect primo avvio → /auth/register se nessun utente ────────────────────
_has_users = False  # cache: una volta trovato un utente, salta la query


@app.middleware("http")
async def first_run_redirect(request: Request, call_next):
    """
    Se non esiste ancora nessun utente nel DB, reindirizza alla registrazione
    del primo account.
    """
    global _has_users
    excluded = ("/auth", "/users/setup", "/static", "/health", "/api/", "/favicon")
    if not _has_users and not any(request.url.path.startswith(p) for p in excluded):
        async with AsyncSessionLocal() as session:
            from app.models.user import User  # import locale per evitare circular
            result = await session.execute(select(User).limit(1))
            if result.scalar_one_or_none() is None:
                return RedirectResponse(url="/auth/register")
            _has_users = True
    return await call_next(request)


# ── Health check ──────────────────────────────────────────────────────────────
@app.get("/health", tags=["Sistema"], summary="Verifica stato applicazione")
async def health_check() -> dict[str, str]:
    """Endpoint per load balancer e container orchestrator."""
    return {"status": "ok", "app": settings.app_name, "env": settings.app_env}
