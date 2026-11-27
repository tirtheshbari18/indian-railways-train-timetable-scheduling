from datetime import UTC, date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class RailwayZone(Base):
    __tablename__ = "railway_zones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    headquarters: Mapped[str] = mapped_column(String(120), nullable=False)
    color_hex: Mapped[str] = mapped_column(String(16), nullable=False, default="#4f46e5")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    provenance: Mapped[str] = mapped_column(String(120), nullable=False, default="OFFICIAL_IR_ORG_STRUCTURE")

    divisions: Mapped[list["RailwayDivision"]] = relationship(
        "RailwayDivision", back_populates="zone", cascade="all, delete-orphan"
    )


class RailwayDivision(Base):
    __tablename__ = "railway_divisions"
    __table_args__ = (UniqueConstraint("zone_id", "code", name="uq_zone_division_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    zone_id: Mapped[int] = mapped_column(ForeignKey("railway_zones.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    headquarters: Mapped[str] = mapped_column(String(120), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    zone: Mapped[RailwayZone] = relationship("RailwayZone", back_populates="divisions")


class StationAlias(Base):
    __tablename__ = "station_aliases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("stations.id", ondelete="CASCADE"), nullable=False, index=True)
    alias_name: Mapped[str] = mapped_column(String(150), nullable=False)
    alias_code: Mapped[str | None] = mapped_column(String(24), nullable=True)


class StationPlatform(Base):
    __tablename__ = "station_platforms"
    __table_args__ = (UniqueConstraint("station_id", "platform_label", name="uq_station_platform_label"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("stations.id", ondelete="CASCADE"), nullable=False, index=True)
    platform_label: Mapped[str] = mapped_column(String(24), nullable=False)
    platform_type: Mapped[str] = mapped_column(String(32), nullable=False, default="main")
    length_meters: Mapped[int | None] = mapped_column(Integer, nullable=True)
    electrified: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    line_info: Mapped[str | None] = mapped_column(String(120), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unverified")
    provenance: Mapped[str] = mapped_column(String(120), nullable=False, default="USER_ENTERED_STUDY_DATA")


class TrainCategory(Base):
    __tablename__ = "train_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    group_name: Mapped[str] = mapped_column(String(48), nullable=False)  # superfast_express, local_suburban, special_services
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)


class TrainCategoryMapping(Base):
    __tablename__ = "train_category_mappings"
    __table_args__ = (UniqueConstraint("train_id", "category_id", name="uq_train_category_map"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    train_id: Mapped[int] = mapped_column(ForeignKey("trains.id", ondelete="CASCADE"), nullable=False, index=True)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("train_categories.id", ondelete="CASCADE"), nullable=False, index=True
    )


class RailwayDistance(Base):
    __tablename__ = "railway_distances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    from_station_id: Mapped[int] = mapped_column(
        ForeignKey("stations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    to_station_id: Mapped[int] = mapped_column(
        ForeignKey("stations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    section_id: Mapped[int | None] = mapped_column(ForeignKey("sections.id", ondelete="SET NULL"), nullable=True)
    line_identifier: Mapped[str] = mapped_column(String(64), nullable=False, default="MAIN-LINE")
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    is_route_reversal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    source_name: Mapped[str] = mapped_column(String(120), nullable=False, default="USER_ENTERED_STUDY_DATA")
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TrainSpecialPeriod(Base):
    __tablename__ = "train_special_periods"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    train_id: Mapped[int] = mapped_column(ForeignKey("trains.id", ondelete="CASCADE"), nullable=False, index=True)
    period_label: Mapped[str] = mapped_column(String(120), nullable=False)
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    valid_to: Mapped[date] = mapped_column(Date, nullable=False)
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)


class TrainCancellation(Base):
    __tablename__ = "train_cancellations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    train_id: Mapped[int] = mapped_column(ForeignKey("trains.id", ondelete="CASCADE"), nullable=False, index=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    cancellation_type: Mapped[str] = mapped_column(String(24), nullable=False, default="full")
    diversion_info: Mapped[str | None] = mapped_column(Text, nullable=True)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_name: Mapped[str] = mapped_column(String(120), nullable=False, default="USER_ENTERED")


class TrainLiveStatus(Base):
    __tablename__ = "train_live_status"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    train_id: Mapped[int] = mapped_column(ForeignKey("trains.id", ondelete="CASCADE"), nullable=False, index=True)
    journey_date: Mapped[date] = mapped_column(Date, nullable=False)
    current_station_code: Mapped[str | None] = mapped_column(String(24), nullable=True)
    previous_station_code: Mapped[str | None] = mapped_column(String(24), nullable=True)
    next_station_code: Mapped[str | None] = mapped_column(String(24), nullable=True)
    delay_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    running_status: Mapped[str] = mapped_column(String(120), nullable=False, default="LIVE_PROVIDER_NOT_CONFIGURED")
    actual_platform: Mapped[str | None] = mapped_column(String(16), nullable=True)
    speed_kmph: Mapped[float | None] = mapped_column(Float, nullable=True)
    eta_destination: Mapped[str | None] = mapped_column(String(32), nullable=True)
    source_provider: Mapped[str] = mapped_column(String(120), nullable=False, default="NO_AUTHORIZED_LIVE_FEED")
    is_live_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )


class RailwayOperationalEvent(Base):
    __tablename__ = "railway_operational_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    version_id: Mapped[int | None] = mapped_column(
        ForeignKey("timetable_versions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    station_id: Mapped[int | None] = mapped_column(ForeignKey("stations.id", ondelete="SET NULL"), nullable=True)
    section_id: Mapped[int | None] = mapped_column(ForeignKey("sections.id", ondelete="SET NULL"), nullable=True)
    primary_train_id: Mapped[int] = mapped_column(ForeignKey("trains.id", ondelete="CASCADE"), nullable=False)
    secondary_train_id: Mapped[int | None] = mapped_column(
        ForeignKey("trains.id", ondelete="SET NULL"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)  # crossing, overtaking, overtaken, reversal, loop_movement, scheduled_meet
    scheduled_time: Mapped[str | None] = mapped_column(String(16), nullable=True)
    event_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    primary_direction: Mapped[str | None] = mapped_column(String(32), nullable=True)
    secondary_direction: Mapped[str | None] = mapped_column(String(32), nullable=True)
    track_line_info: Mapped[str | None] = mapped_column(String(120), nullable=True)
    source_name: Mapped[str] = mapped_column(String(120), nullable=False, default="TIMETABLE_ANALYSIS")
    verification_status: Mapped[str] = mapped_column(
        String(48), nullable=False, default="timetable_derived_possibility"
    )


class DataSource(Base):
    __tablename__ = "data_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    provider_type: Mapped[str] = mapped_column(String(48), nullable=False)
    dataset_version: Mapped[str] = mapped_column(String(64), nullable=False, default="1.0.0")
    license_info: Mapped[str] = mapped_column(String(200), nullable=False)
    coverage_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    record_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    validation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="verified")
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
