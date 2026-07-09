from sqlalchemy import Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Misurazione(Base):
    __tablename__ = "misurazioni_pt"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cliente_id: Mapped[int] = mapped_column(Integer, ForeignKey("clienti.id", ondelete="CASCADE"), nullable=False)
    data: Mapped[str] = mapped_column(String(10), nullable=False)

    # Composizione corporea
    peso_kg: Mapped[float | None] = mapped_column(Float)
    bmi: Mapped[float | None] = mapped_column(Float)
    perc_grasso: Mapped[float | None] = mapped_column(Float)
    massa_magra_kg: Mapped[float | None] = mapped_column(Float)
    massa_grassa_kg: Mapped[float | None] = mapped_column(Float)
    acqua_perc: Mapped[float | None] = mapped_column(Float)

    # Macros
    kcal_giornaliere: Mapped[int | None] = mapped_column(Integer)
    proteine_g: Mapped[int | None] = mapped_column(Integer)
    carboidrati_g: Mapped[int | None] = mapped_column(Integer)
    grassi_g: Mapped[int | None] = mapped_column(Integer)

    # Parametri vitali
    pressione_sistolica: Mapped[int | None] = mapped_column(Integer)
    pressione_diastolica: Mapped[int | None] = mapped_column(Integer)
    frequenza_cardiaca: Mapped[int | None] = mapped_column(Integer)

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

    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str | None] = mapped_column(String(26), server_default="(datetime('now'))")
