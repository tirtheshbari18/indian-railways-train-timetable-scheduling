from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ServiceType = Literal["express", "superfast", "passenger", "freight_study", "emu"]
VersionStatus = Literal["draft", "in_review", "published", "archived"]

HHMM_PATTERN = r"^(?:[01]\d|2[0-3]):[0-5]\d$"
DAYS_MASK_PATTERN = r"^[01]{7}$"


def validate_days_mask(value: str) -> str:
    if value == "0000000":
        raise ValueError("running_days_mask must enable at least one day of the week")
    return value


class TrainBase(BaseModel):
    train_number: str = Field(min_length=2, max_length=24, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=150)
    alternative_names: str | None = Field(default=None, max_length=255)
    service_type: str = Field(default="express", min_length=2, max_length=32)
    frequency_type: str = Field(default="daily", min_length=2, max_length=32)
    running_days_mask: str = Field(default="1111111", pattern=DAYS_MASK_PATTERN)
    source_station_code: str | None = Field(default=None, max_length=24)
    destination_station_code: str | None = Field(default=None, max_length=24)
    return_train_number: str | None = Field(default=None, max_length=24)
    operating_period: str | None = Field(default=None, max_length=120)
    effective_date: date | None = None
    cancellation_status: str = Field(default="active", max_length=32)
    diversion_info: str | None = Field(default=None, max_length=500)
    default_rake_type: str | None = Field(default=None, max_length=64)
    notes: str | None = Field(default=None, max_length=1000)
    provenance: str = Field(default="USER_ENTERED_STUDY_DATA", min_length=2, max_length=120)

    @field_validator("running_days_mask")
    @classmethod
    def check_days_mask(cls, v: str) -> str:
        return validate_days_mask(v)


class TrainCreate(TrainBase):
    pass


class TrainUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    service_type: ServiceType | None = None
    running_days_mask: str | None = Field(default=None, pattern=DAYS_MASK_PATTERN)
    default_rake_type: str | None = Field(default=None, max_length=64)
    notes: str | None = Field(default=None, max_length=1000)
    provenance: str | None = Field(default=None, min_length=2, max_length=120)

    @field_validator("running_days_mask")
    @classmethod
    def check_days_mask(cls, v: str | None) -> str | None:
        if v is not None:
            return validate_days_mask(v)
        return v


class TrainOut(TrainBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime


class TimetableVersionCreate(BaseModel):
    version_code: str = Field(min_length=2, max_length=48, pattern=r"^[A-Za-z0-9_-]+$")
    title: str = Field(min_length=2, max_length=180)
    description: str | None = Field(default=None, max_length=2000)
    effective_from: date | None = None
    effective_to: date | None = None
    clone_from_version_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_dates(self) -> "TimetableVersionCreate":
        if self.effective_from and self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("effective_to must be on or after effective_from")
        return self


class TimetableVersionUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=180)
    description: str | None = Field(default=None, max_length=2000)
    effective_from: date | None = None
    effective_to: date | None = None


class TimetableVersionStatusChange(BaseModel):
    status: VersionStatus
    review_notes: str | None = Field(default=None, max_length=2000)


class TimetableVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    version_code: str
    title: str
    description: str | None
    status: str
    base_version_id: int | None
    effective_from: date | None
    effective_to: date | None
    planning_disclaimer: str
    created_by_id: int | None
    reviewed_by_id: int | None
    review_notes: str | None
    created_at: datetime
    updated_at: datetime


class ScheduleStopIn(BaseModel):
    stop_sequence: int = Field(ge=1, le=200)
    station_id: int = Field(gt=0)
    section_id: int | None = Field(default=None, gt=0)
    arrival_time: str | None = Field(default=None, pattern=HHMM_PATTERN)
    arrival_day_offset: int = Field(default=0, ge=0, le=14)
    departure_time: str | None = Field(default=None, pattern=HHMM_PATTERN)
    departure_day_offset: int = Field(default=0, ge=0, le=14)
    platform_number: str | None = Field(default=None, max_length=16)
    platform_verification_status: str = Field(default="unverified", max_length=24)
    min_halt_minutes: int = Field(default=2, ge=0, le=240)
    is_stopping: bool = True
    is_technical_halt: bool = False
    is_operational_point: bool = False
    route_line_id: str | None = Field(default=None, max_length=64)
    distance_from_prev_km: float | None = Field(default=None, ge=0.0, le=5000.0)
    distance_km: float = Field(default=0.0, ge=0.0, le=10000.0)
    remarks: str | None = Field(default=None, max_length=255)


class ScheduleStopOut(ScheduleStopIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    station_code: str | None = None
    station_name: str | None = None
    halt_minutes: int | None = None
    section_run_minutes: int | None = None


class TrainScheduleUpsert(BaseModel):
    train_id: int = Field(gt=0)
    running_days_mask: str = Field(default="1111111", pattern=DAYS_MASK_PATTERN)
    is_active: bool = True
    notes: str | None = Field(default=None, max_length=1000)
    stops: list[ScheduleStopIn] = Field(min_length=2)

    @field_validator("running_days_mask")
    @classmethod
    def check_days_mask(cls, v: str) -> str:
        return validate_days_mask(v)


class TrainScheduleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    version_id: int
    train_id: int
    train_number: str
    train_name: str
    service_type: str
    running_days_mask: str
    is_active: bool
    notes: str | None
    created_at: datetime
    updated_at: datetime
    stops: list[ScheduleStopOut]


class ValidationIssue(BaseModel):
    severity: Literal["error", "warning", "info"]
    category: Literal[
        "impossible_time",
        "min_halt",
        "section_speed",
        "section_min_runtime",
        "platform_invalid",
        "platform_overlap",
        "section_overlap",
        "structure",
    ]
    code: str
    message: str
    train_schedule_id: int | None = None
    train_number: str | None = None
    other_train_schedule_id: int | None = None
    other_train_number: str | None = None
    station_code: str | None = None
    section_code: str | None = None
    day_of_week: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class ValidationReport(BaseModel):
    version_id: int
    version_code: str
    is_planning_valid: bool
    error_count: int
    warning_count: int
    disclaimer: str
    issues: list[ValidationIssue]


class VersionCompareStopDiff(BaseModel):
    station_code: str
    station_name: str
    change_type: Literal["added", "removed", "modified", "unchanged"]
    from_arrival: str | None = None
    to_arrival: str | None = None
    from_departure: str | None = None
    to_departure: str | None = None
    arrival_shift_minutes: int | None = None
    departure_shift_minutes: int | None = None
    from_platform: str | None = None
    to_platform: str | None = None


class VersionCompareTrainDiff(BaseModel):
    train_number: str
    train_name: str
    change_type: Literal["added", "removed", "modified", "unchanged"]
    from_running_days: str | None = None
    to_running_days: str | None = None
    stop_diffs: list[VersionCompareStopDiff] = Field(default_factory=list)


class VersionCompareReport(BaseModel):
    base_version_id: int
    base_version_code: str
    target_version_id: int
    target_version_code: str
    disclaimer: str
    added_trains: int
    removed_trains: int
    modified_trains: int
    unchanged_trains: int
    train_diffs: list[VersionCompareTrainDiff]


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_email: str
    action: str
    entity_type: str
    entity_id: str | None
    version_id: int | None
    summary: str
    diff_json: str | None
    created_at: datetime


class BulkImportResult(BaseModel):
    dry_run: bool
    imported_trains: int
    imported_stops: int
    errors: list[str]
    warnings: list[str]
    disclaimer: str
