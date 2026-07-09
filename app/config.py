"""
Impostazioni globali.

Tutti i percorsi sono derivati dinamicamente dalla posizione di questo file,
così il progetto funziona identico su qualsiasi PC (OneDrive, path utente
diversi, ecc.). I default possono comunque essere sovrascritti da .env.
"""

import shutil
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Root del progetto = cartella che contiene app/ (indipendente da CWD e da PC)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
# Cartella experiments/ che contiene i progetti fratelli (IronMan, Fitness…)
EXPERIMENTS_DIR = PROJECT_ROOT.parent


def _default_ffmpeg() -> str:
    """ffmpeg bundled dal progetto Fitness se esiste, altrimenti quello nel PATH."""
    bundled = EXPERIMENTS_DIR / "Fitness" / "server" / "node_modules" / "ffmpeg-static" / "ffmpeg.exe"
    if bundled.exists():
        return str(bundled)
    return shutil.which("ffmpeg") or "ffmpeg"


class Settings(BaseSettings):
    """Impostazioni globali caricate da variabili d'ambiente / file .env."""

    app_name: str = "IronMan Training Manager"
    app_env: str = "development"
    secret_key: str = "change-me-in-production"
    database_url: str = f"sqlite+aiosqlite:///{PROJECT_ROOT / 'ironman.db'}"

    # Integrazione Fitness: DB SQLite di FitManager (progetto fratello, legacy bridge)
    fitness_db_path: str = str(EXPERIMENTS_DIR / "Fitness" / "data" / "fitness.db")
    fitness_api_url: str = "http://localhost:3001"

    # FitManager integrato: directory media PT (assoluta, derivata dalla root)
    pt_data_dir: str = str(PROJECT_ROOT / "data")

    # ffmpeg: binario bundled di ffmpeg-static (Node) se presente, altrimenti PATH
    ffmpeg_path: str = _default_ffmpeg()

    # ── Sessioni / Auth ────────────────────────────────────────────────────────
    session_cookie_name: str = "ironman_session"
    session_max_age_days: int = 30

    # ── AI Provider ───────────────────────────────────────────────────────────
    ai_provider: str = "ollama"                  # "ollama" (gratuito) o "anthropic"

    # Ollama (locale, gratuito – default)
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"

    # Anthropic Claude (a pagamento, richiede API key)
    anthropic_api_key: str = ""
    ai_coach_model: str = "claude-opus-4-8"
    ai_plan_model: str = "claude-opus-4-8"

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"), env_file_encoding="utf-8"
    )


settings = Settings()
