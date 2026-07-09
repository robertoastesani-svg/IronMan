"""
Sicurezza: hashing password (bcrypt) e token di sessione firmati (itsdangerous).

Il token di sessione è un cookie HTTP-only firmato con secret_key:
niente stato server-side, funziona con qualsiasi numero di worker.
"""

import bcrypt
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.config import settings

# Hash placeholder usato dal vecchio wizard di setup (pre-auth).
# Al primo login l'account viene "reclamato" impostando la password fornita.
PLACEHOLDER_HASH = "$2b$12$placeholder_changeme"

_serializer = URLSafeTimedSerializer(settings.secret_key, salt="ironman-session")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("ascii"))
    except ValueError:
        # hash malformato (es. placeholder) → mai valido
        return False


def create_session_token(user_id: int) -> str:
    return _serializer.dumps({"uid": user_id})


def decode_session_token(token: str) -> int | None:
    """Ritorna lo user_id se il token è valido e non scaduto, altrimenti None."""
    try:
        data = _serializer.loads(
            token, max_age=settings.session_max_age_days * 86400
        )
        return int(data["uid"])
    except (BadSignature, SignatureExpired, KeyError, TypeError, ValueError):
        return None
