from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

TrackType = Literal["single", "double", "multiple"]


class StationBase(BaseModel):
    code: str = Field(min_length=2, max_length=24, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=150)
    zone_label: str = Field(default="STUDY-CORRIDOR", min_length=2, max_length=64)
    km_from_origin: float = Field(default=0.0, ge=0.0, le=10000.0)
    platform_count: int = Field(default=2, ge=1, le=30)
    default_min_halt_minutes: int = Field(default=2, ge=0, le=120)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    state: str | None = Field(default=None, max_length=80)
    district: str | None = Field(default=None, max_length=80)
    city: str | None = Field(default=None, max_length=80)
    station_category: str | None = Field(default=None, max_length=32)
    station_type: str = Field(default="regular", max_length=32)
    elevation_m: float | None = Field(default=None, ge=-50.0, le=5000.0)
    track_gauge: str = Field(default="BG_1676", max_length=32)
    electrification_status: str = Field(default="unknown", max_length=32)
    line_count: int | None = Field(default=None, ge=1, le=20)
    notes: str | None = Field(default=None, max_length=1000)
    provenance: str = Field(default="USER_ENTERED_STUDY_DATA", min_length=2, max_length=120)


class StationCreate(StationBase):
    pass


class StationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    zone_label: str | None = Field(default=None, min_length=2, max_length=64)
    km_from_origin: float | None = Field(default=None, ge=0.0, le=10000.0)
    platform_count: int | None = Field(default=None, ge=1, le=30)
    default_min_halt_minutes: int | None = Field(default=None, ge=0, le=120)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    state: str | None = Field(default=None, max_length=80)
    station_type: str | None = Field(default=None, max_length=32)
    electrification_status: str | None = Field(default=None, max_length=32)
    notes: str | None = Field(default=None, max_length=1000)
    provenance: str | None = Field(default=None, min_length=2, max_length=120)


class StationOut(StationBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime


class SectionBase(BaseModel):
    code: str = Field(min_length=2, max_length=48, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=150)
    from_station_id: int = Field(gt=0)
    to_station_id: int = Field(gt=0)
    distance_km: float = Field(gt=0.0, le=1000.0)
    track_type: TrackType = "double"
    max_planning_speed_kmph: float = Field(default=110.0, gt=5.0, le=350.0)
    min_running_minutes: int = Field(default=10, ge=1, le=600)
    headway_minutes: int = Field(default=8, ge=0, le=120)
    notes: str | None = Field(default=None, max_length=1000)
    provenance: str = Field(default="USER_ENTERED_STUDY_DATA", min_length=2, max_length=120)

    @model_validator(mode="after")
    def validate_endpoints(self) -> "SectionBase":
        if self.from_station_id == self.to_station_id:
            raise ValueError("from_station_id and to_station_id must be different stations")
        return self


class SectionCreate(SectionBase):
    pass


class SectionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    distance_km: float | None = Field(default=None, gt=0.0, le=1000.0)
    track_type: TrackType | None = None
    max_planning_speed_kmph: float | None = Field(default=None, gt=5.0, le=350.0)
    min_running_minutes: int | None = Field(default=None, ge=1, le=600)
    headway_minutes: int | None = Field(default=None, ge=0, le=120)
    notes: str | None = Field(default=None, max_length=1000)
    provenance: str | None = Field(default=None, min_length=2, max_length=120)


class SectionOut(SectionBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    from_station: StationOut | None = None
    to_station: StationOut | None = None


class MasterBulkImportResult(BaseModel):
    dry_run: bool
    entity_type: Literal["stations", "trains"]
    created_count: int
    updated_count: int
    errors: list[str]
    warnings: list[str]
