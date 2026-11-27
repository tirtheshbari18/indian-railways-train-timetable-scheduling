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


class Train(Base):
    __tablename__ = "trains"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    train_number: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    alternative_names: Mapped[str | None] = mapped_column(String(255), nullable=True)
    service_type: Mapped[str] = mapped_column(String(32), nullable=False, default="express")
    frequency_type: Mapped[str] = mapped_column(String(32), nullable=False, default="daily")
    running_days_mask: Mapped[str] = mapped_column(String(7), nullable=False, default="1111111")
    source_station_code: Mapped[str | None] = mapped_column(String(24), nullable=True)
    destination_station_code: Mapped[str | None] = mapped_column(String(24), nullable=True)
    return_train_number: Mapped[str | None] = mapped_column(String(24), nullable=True)
    operating_period: Mapped[str | None] = mapped_column(String(120), nullable=True)
    effective_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    cancellation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    diversion_info: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_rake_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    provenance: Mapped[str] = mapped_column(String(120), nullable=False, default="SYNTHETIC_DEMO_DATA")
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )


class TimetableVersion(Base):
    __tablename__ = "timetable_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    version_code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")  # draft, in_review, published, archived
    base_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("timetable_versions.id", ondelete="SET NULL"), nullable=True
    )
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    planning_disclaimer: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="PLANNING CHECK ONLY — User-entered study schedule. Not a certified operating plan.",
    )
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    schedules: Mapped[list["TrainSchedule"]] = relationship(
        "TrainSchedule", back_populates="version", cascade="all, delete-orphan"
    )


class TrainSchedule(Base):
    __tablename__ = "train_schedules"
    __table_args__ = (UniqueConstraint("version_id", "train_id", name="uq_version_train"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    version_id: Mapped[int] = mapped_column(
        ForeignKey("timetable_versions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    train_id: Mapped[int] = mapped_column(ForeignKey("trains.id", ondelete="RESTRICT"), nullable=False, index=True)
    running_days_mask: Mapped[str] = mapped_column(String(7), nullable=False, default="1111111")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    version: Mapped[TimetableVersion] = relationship("TimetableVersion", back_populates="schedules")
    train: Mapped[Train] = relationship("Train")
    stops: Mapped[list["ScheduleStop"]] = relationship(
        "ScheduleStop",
        back_populates="train_schedule",
        cascade="all, delete-orphan",
        order_by="ScheduleStop.stop_sequence",
    )


class ScheduleStop(Base):
    __tablename__ = "schedule_stops"
    __table_args__ = (UniqueConstraint("train_schedule_id", "stop_sequence", name="uq_schedule_stop_seq"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    train_schedule_id: Mapped[int] = mapped_column(
        ForeignKey("train_schedules.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stop_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    station_id: Mapped[int] = mapped_column(ForeignKey("stations.id", ondelete="RESTRICT"), nullable=False, index=True)
    section_id: Mapped[int | None] = mapped_column(ForeignKey("sections.id", ondelete="SET NULL"), nullable=True)
    arrival_time: Mapped[str | None] = mapped_column(String(5), nullable=True)  # "HH:MM"
    arrival_day_offset: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    departure_time: Mapped[str | None] = mapped_column(String(5), nullable=True)  # "HH:MM"
    departure_day_offset: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    platform_number: Mapped[str | None] = mapped_column(String(16), nullable=True)
    platform_verification_status: Mapped[str] = mapped_column(String(24), nullable=False, default="unverified")
    min_halt_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    is_stopping: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_technical_halt: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_operational_point: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    route_line_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    distance_from_prev_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    remarks: Mapped[str | None] = mapped_column(String(255), nullable=True)

    train_schedule: Mapped[TrainSchedule] = relationship("TrainSchedule", back_populates="stops")
    station = relationship("Station")
    section = relationship("Section")
