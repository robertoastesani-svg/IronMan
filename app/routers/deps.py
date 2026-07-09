"""
Dipendenze FastAPI condivise tra i router.

`get_current_user` legge il cookie di sessione firmato e carica l'utente.
Se assente/scaduto/invalido → 401; l'exception handler in main.py
redirige le richieste HTML verso /auth/login.
"""

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models.user import User
from app.services.security import decode_session_token


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    """Restituisce l'utente autenticato dalla sessione (cookie firmato)."""
    token = request.cookies.get(settings.session_cookie_name)
    user_id = decode_session_token(token) if token else None

    if user_id is not None:
        user = await db.get(User, user_id)
        if user is not None and user.is_active:
            return user

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Autenticazione richiesta.",
    )
