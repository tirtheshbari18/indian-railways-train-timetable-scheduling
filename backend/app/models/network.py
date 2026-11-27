from datetime import UTC, datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Station(Base):
    __tablename__ = "stations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    zone_label: Mapped[str] = mapped_column(String(64), nullable=False, default="STUDY-CORRIDOR")
    zone_id: Mapped[int | None] = mapped_column(ForeignKey("railway_zones.id", ondelete="SET NULL"), nullable=True)
    division_id: Mapped[int | None] = mapped_column(
        ForeignKey("railway_divisions.id", ondelete="SET NULL"), nullable=True
    )
    state: Mapped[str | None] = mapped_column(String(80), nullable=True)
    district: Mapped[str | None] = mapped_column(String(80), nullable=True)
    city: Mapped[str | None] = mapped_column(String(80), nullable=True)
    station_category: Mapped[str | None] = mapped_column(String(32), nullable=True)
    station_type: Mapped[str] = mapped_column(String(32), nullable=False, default="regular")
    km_from_origin: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    platform_count: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    default_min_halt_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    elevation_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    track_gauge: Mapped[str] = mapped_column(String(32), nullable=False, default="BG_1676")
    electrification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")
    line_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    provenance: Mapped[str] = mapped_column(String(120), nullable=False, default="SYNTHETIC_DEMO_DATA")
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )


class Section(Base):
    __tablename__ = "sections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    from_station_id: Mapped[int] = mapped_column(ForeignKey("stations.id", ondelete="RESTRICT"), nullable=False)
    to_station_id: Mapped[int] = mapped_column(ForeignKey("stations.id", ondelete="RESTRICT"), nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    track_type: Mapped[str] = mapped_column(String(24), nullable=False, default="double")  # single, double, multiple
    max_planning_speed_kmph: Mapped[float] = mapped_column(Float, nullable=False, default=110.0)
    min_running_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    headway_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=8)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    provenance: Mapped[str] = mapped_column(String(120), nullable=False, default="SYNTHETIC_DEMO_DATA")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )

    from_station: Mapped[Station] = relationship("Station", foreign_keys=[from_station_id])
    to_station: Mapped[Station] = relationship("Station", foreign_keys=[to_station_id])
