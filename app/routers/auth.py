"""
Router Autenticazione – login, registrazione, logout.

Sessione = cookie HTTP-only firmato (vedi services/security.py).

Nota migrazione: gli account creati dal vecchio wizard hanno una password
placeholder. Il primo login con quell'account imposta la password fornita
("claim" dell'account).
"""

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models.user import User
from app.services.security import (
    PLACEHOLDER_HASH,
    create_session_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Auth"])
templates = Jinja2Templates(directory="app/templates")


def _login_response(user: User, next_url: str = "/") -> RedirectResponse:
    """Redirect con cookie di sessione impostato."""
    if not next_url.startswith("/") or next_url.startswith("//"):
        next_url = "/"
    resp = RedirectResponse(next_url, status_code=status.HTTP_303_SEE_OTHER)
    resp.set_cookie(
        key=settings.session_cookie_name,
        value=create_session_token(user.id),
        max_age=settings.session_max_age_days * 86400,
        httponly=True,
        samesite="lax",
    )
    return resp


# ── Login ─────────────────────────────────────────────────────────────────────

@router.get("/login", response_class=HTMLResponse, name="auth_login")
async def login_page(request: Request, next: str = "/") -> HTMLResponse:
    return templates.TemplateResponse(
        "auth/login.html", {"request": request, "next": next}
    )


@router.post("/login", response_class=HTMLResponse, name="auth_login_post")
async def login_submit(
    request: Request,
    identity: str = Form(...),          # username o email
    password: str = Form(...),
    next: str = Form("/"),
    db: AsyncSession = Depends(get_db),
) -> HTMLResponse:
    ident = identity.strip().lower()
    res = await db.execute(
        select(User).where(
            or_(User.email == ident, User.username == identity.strip())
        )
    )
    user = res.scalar_one_or_none()

    error = None
    if user is None or not user.is_active:
        error = "Utente non trovato."
    elif user.hashed_password == PLACEHOLDER_HASH:
        # Account pre-auth: il primo login imposta la password
        user.hashed_password = hash_password(password)
        await db.commit()
    elif not verify_password(password, user.hashed_password):
        error = "Password errata."

    if error:
        return templates.TemplateResponse(
            "auth/login.html",
            {"request": request, "next": next, "error": error, "identity": identity},
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return _login_response(user, next)


# ── Registrazione ─────────────────────────────────────────────────────────────

@router.get("/register", response_class=HTMLResponse, name="auth_register")
async def register_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse("auth/register.html", {"request": request})


@router.post("/register", response_class=HTMLResponse, name="auth_register_post")
async def register_submit(
    request: Request,
    username: str = Form(...),
    email: str = Form(...),
    full_name: str = Form(""),
    password: str = Form(...),
    password_confirm: str = Form(...),
    db: AsyncSession = Depends(get_db),
) -> HTMLResponse:
    username = username.strip()
    email = email.strip().lower()

    def _err(msg: str) -> HTMLResponse:
        return templates.TemplateResponse(
            "auth/register.html",
            {
                "request": request, "error": msg,
                "username": username, "email": email, "full_name": full_name,
            },
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if len(password) < 8:
        return _err("La password deve avere almeno 8 caratteri.")
    if password != password_confirm:
        return _err("Le password non coincidono.")
    if not username or not email:
        return _err("Username ed email sono obbligatori.")

    res = await db.execute(
        select(User).where(or_(User.email == email, User.username == username))
    )
    if res.scalar_one_or_none():
        return _err("Username o email già registrati.")

    user = User(
        username=username,
        email=email,
        full_name=full_name.strip() or None,
        hashed_password=hash_password(password),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    return _login_response(user, "/users/profile")


# ── Logout ────────────────────────────────────────────────────────────────────

@router.post("/logout", name="auth_logout")
async def logout() -> RedirectResponse:
    resp = RedirectResponse("/auth/login", status_code=status.HTTP_303_SEE_OTHER)
    resp.delete_cookie(settings.session_cookie_name)
    return resp
