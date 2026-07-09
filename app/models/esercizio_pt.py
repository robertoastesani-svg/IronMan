import re

from sqlalchemy import Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

_YT_RE = re.compile(r"(?:v=|youtu\.be/|embed/|shorts/|/v/)([A-Za-z0-9_-]{11})")


class EsercizioPT(Base):
    __tablename__ = "esercizi_pt"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    nome: Mapped[str] = mapped_column(String(200), nullable=False)
    descrizione: Mapped[str | None] = mapped_column(Text)
    tipologia: Mapped[str] = mapped_column(String(50), nullable=False)
    livello: Mapped[str] = mapped_column(String(20), nullable=False)
    muscoli_coinvolti: Mapped[str | None] = mapped_column(String(300))
    note: Mapped[str | None] = mapped_column(Text)

    # Video: file caricato (video_path) oppure link esterno YouTube (video_url)
    video_filename: Mapped[str | None] = mapped_column(String(200))
    video_path: Mapped[str | None] = mapped_column(String(500))
    thumbnail_path: Mapped[str | None] = mapped_column(String(500))
    durata_secondi: Mapped[int | None] = mapped_column(Integer)
    video_url: Mapped[str | None] = mapped_column(String(500))  # link YouTube

    created_at: Mapped[str | None] = mapped_column(String(26), server_default="(datetime('now'))")

    @property
    def youtube_id(self) -> str | None:
        """ID del video YouTube estratto da video_url, se presente."""
        if not self.video_url:
            return None
        m = _YT_RE.search(self.video_url)
        return m.group(1) if m else None

    @property
    def has_video(self) -> bool:
        """True se c'è un video (file caricato o link YouTube)."""
        return bool(self.video_path or self.video_url)
