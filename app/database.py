"""
Configurazione asincrona di SQLAlchemy.

Strategia di scalabilità:
  - Sviluppo  → SQLite  (sqlite+aiosqlite)
  - Produzione → PostgreSQL (postgresql+asyncpg) cambiando solo DATABASE_URL in .env
"""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

# ── Engine ───────────────────────────────────────────────────────────────────
# echo=True logga ogni query SQL in dev; disattivare in produzione.
engine = create_async_engine(
    settings.database_url,
    echo=settings.is_development,
    # pool_pre_ping mantiene le connessioni vive su PostgreSQL
    pool_pre_ping=True,
)

# ── Session factory ───────────────────────────────────────────────────────────
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    expire_on_commit=False,  # evita lazy-load dopo commit in contesti async
    class_=AsyncSession,
)


# ── Base declarativa ─────────────────────────────────────────────────────────
class Base(DeclarativeBase):
    """Classe base per tutti i modelli ORM del progetto."""
    pass


# ── Dependency FastAPI ────────────────────────────────────────────────────────
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency injection per FastAPI.
    Garantisce commit automatico al termine, rollback in caso di eccezione,
    e chiusura della sessione in ogni caso (finally).

    Utilizzo nei router:
        db: AsyncSession = Depends(get_db)
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# ── Inizializzazione schema ───────────────────────────────────────────────────
async def init_db() -> None:
    """
    Crea tutte le tabelle al primo avvio (solo sviluppo / test).
    In produzione utilizzare Alembic: `alembic upgrade head`.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
