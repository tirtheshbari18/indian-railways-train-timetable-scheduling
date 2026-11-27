from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RailwayDivisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    zone_id: int
    code: str
    name: str
    headquarters: str
    notes: str | None = None


class RailwayZoneOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    headquarters: str
    color_hex: str
    notes: str | None = None
    provenance: str
    divisions: list[RailwayDivisionOut] = Field(default_factory=list)
    station_count: int = 0
    train_count: int = 0


class TrainCategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    group_name: str
    description: str | None = None


class StationPlatformCreate(BaseModel):
    platform_label: str = Field(min_length=1, max_length=24)
    platform_type: Literal["main", "loop", "terminal", "suburban"] = "main"
    length_meters: int | None = Field(default=None, ge=50, le=1500)
    electrified: bool | None = None
    line_info: str | None = Field(default=None, max_length=120)
    verification_status: Literal["verified", "unverified", "user_entered"] = "user_entered"
    provenance: str = Field(default="USER_ENTERED_STUDY_DATA", min_length=2, max_length=120)


class StationPlatformOut(StationPlatformCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    station_id: int


class StationDetailOut(BaseModel):
    id: int
    code: str
    name: str
    zone_label: str
    state: str | None = None
    district: str | None = None
    city: str | None = None
    station_category: str | None = None
    station_type: str = "regular"
    km_from_origin: float
    platform_count: int
    default_min_halt_minutes: int
    latitude: float | None = None
    longitude: float | None = None
    elevation_m: float | None = None
    track_gauge: str = "BG_1676"
    electrification_status: str = "unknown"
    line_count: int | None = None
    provenance: str
    platforms: list[StationPlatformOut] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)


class RailwayDistanceCreate(BaseModel):
    from_station_id: int = Field(gt=0)
    to_station_id: int = Field(gt=0)
    section_id: int | None = Field(default=None, gt=0)
    line_identifier: str = Field(default="MAIN-LINE", min_length=2, max_length=64)
    distance_km: float = Field(gt=0.0, le=2000.0)
    is_route_reversal: bool = False
    source_name: str = Field(default="USER_ENTERED_STUDY_DATA", min_length=2, max_length=120)


class RailwayDistanceOut(RailwayDistanceCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    from_station_code: str = ""
    from_station_name: str = ""
    to_station_code: str = ""
    to_station_name: str = ""
    last_verified_at: datetime | None = None


class OperationalEventOut(BaseModel):
    id: int
    version_id: int | None = None
    station_code: str | None = None
    station_name: str | None = None
    section_code: str | None = None
    primary_train_number: str
    primary_train_name: str
    secondary_train_number: str | None = None
    secondary_train_name: str | None = None
    event_type: str
    scheduled_time: str | None = None
    event_date: date | None = None
    primary_direction: str | None = None
    secondary_direction: str | None = None
    track_line_info: str | None = None
    source_name: str
    verification_status: str


class LiveTrainStatusOut(BaseModel):
    train_number: str
    train_name: str
    journey_date: date
    current_station_code: str | None = None
    previous_station_code: str | None = None
    next_station_code: str | None = None
    delay_minutes: int | None = None
    running_status: str
    actual_platform: str | None = None
    speed_kmph: float | None = None
    eta_destination: str | None = None
    source_provider: str
    is_live_verified: bool
    notice: str


class DataSourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    provider_type: str
    dataset_version: str
    license_info: str
    coverage_notes: str | None = None
    record_count: int
    validation_status: str
    last_synced_at: datetime | None = None
    created_at: datetime


class DatasetCoverageOut(BaseModel):
    total_trains_imported: int
    total_stations_imported: int
    total_route_stops_imported: int
    total_railway_sections_imported: int
    total_platforms_verified: int
    total_special_trains_imported: int
    total_zones_loaded: int
    total_divisions_loaded: int
    missing_information_count: int
    duplicate_records_count: int
    last_successful_update: datetime | None = None
    dataset_version: str
    coverage_notice: str


class BetweenStationsTrainResult(BaseModel):
    train_schedule_id: int
    train_number: str
    train_name: str
    service_type: str
    categories: list[str] = Field(default_factory=list)
    frequency_type: str = "daily"
    running_days_mask: str
    origin_station_code: str
    origin_station_name: str
    destination_station_code: str
    destination_station_name: str
    from_station_code: str
    from_station_name: str
    from_departure_time: str | None = None
    from_departure_day_offset: int = 0
    from_platform: str | None = None
    from_platform_status: str = "unverified"
    from_is_stopping: bool = True
    to_station_code: str
    to_station_name: str
    to_arrival_time: str | None = None
    to_arrival_day_offset: int = 0
    to_platform: str | None = None
    to_platform_status: str = "unverified"
    to_is_stopping: bool = True
    intermediate_stops_count: int
    segment_distance_km: float
    segment_duration_minutes: int | None = None
    cancellation_status: str = "active"
    live_status_label: str = "Live Feed Not Configured"


class BetweenStationsResponse(BaseModel):
    version_id: int
    version_code: str
    from_query: str
    to_query: str
    journey_date: date | None = None
    include_pass_through: bool
    total_results: int
    results: list[BetweenStationsTrainResult]
    notice: str
