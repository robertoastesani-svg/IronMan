from sqlalchemy import Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Cliente(Base):
    __tablename__ = "clienti"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Anagrafica
    nome: Mapped[str] = mapped_column(String(100), nullable=False)
    cognome: Mapped[str] = mapped_column(String(100), nullable=False)
    data_nascita: Mapped[str | None] = mapped_column(String(10))
    sesso: Mapped[str | None] = mapped_column(String(1))
    email: Mapped[str | None] = mapped_column(String(200))
    telefono: Mapped[str | None] = mapped_column(String(30))

    # Dati fisici
    altezza_cm: Mapped[float | None] = mapped_column(Float)
    peso_kg: Mapped[float | None] = mapped_column(Float)
    bmi: Mapped[float | None] = mapped_column(Float)

    # Composizione corporea
    perc_grasso: Mapped[float | None] = mapped_column(Float)
    massa_magra_kg: Mapped[float | None] = mapped_column(Float)
    massa_grassa_kg: Mapped[float | None] = mapped_column(Float)
    acqua_perc: Mapped[float | None] = mapped_column(Float)

    # Misure antropometriche
    vita_cm: Mapped[float | None] = mapped_column(Float)
    fianchi_cm: Mapped[float | None] = mapped_column(Float)
    torace_cm: Mapped[float | None] = mapped_column(Float)
    spalle_cm: Mapped[float | None] = mapped_column(Float)
    braccio_dx_cm: Mapped[float | None] = mapped_column(Float)
    braccio_sx_cm: Mapped[float | None] = mapped_column(Float)
    coscia_dx_cm: Mapped[float | None] = mapped_column(Float)
    coscia_sx_cm: Mapped[float | None] = mapped_column(Float)
    polpaccio_dx_cm: Mapped[float | None] = mapped_column(Float)
    polpaccio_sx_cm: Mapped[float | None] = mapped_column(Float)

    # Anamnesi
    patologie: Mapped[str | None] = mapped_column(Text)
    farmaci: Mapped[str | None] = mapped_column(Text)
    infortuni: Mapped[str | None] = mapped_column(Text)
    note_anamnesi: Mapped[str | None] = mapped_column(Text)

    # Livelli
    livello_attivita: Mapped[str | None] = mapped_column(String(50))
    livello_competenza: Mapped[str | None] = mapped_column(String(50))

    # Obiettivi
    obiettivo_principale: Mapped[str | None] = mapped_column(String(200))
    obiettivo_note: Mapped[str | None] = mapped_column(Text)

    # Macros giornalieri
    kcal_giornaliere: Mapped[int | None] = mapped_column(Integer)
    proteine_g: Mapped[int | None] = mapped_column(Integer)
    carboidrati_g: Mapped[int | None] = mapped_column(Integer)
    grassi_g: Mapped[int | None] = mapped_column(Integer)

    created_at: Mapped[str | None] = mapped_column(String(26), server_default="(datetime('now'))")

    @property
    def nome_completo(self) -> str:
        return f"{self.nome} {self.cognome}"
