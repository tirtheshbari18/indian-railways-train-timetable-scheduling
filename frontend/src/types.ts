export type UserRole = "admin" | "planner" | "reviewer";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface Station {
  id: number;
  code: string;
  name: string;
  zone_label: string;
  km_from_origin: number;
  platform_count: number;
  default_min_halt_minutes: number;
  latitude?: number | null;
  longitude?: number | null;
  station_type?: string;
  track_gauge?: string;
  electrification_status?: string;
  notes?: string | null;
  provenance: string;
  created_at: string;
}

export interface Section {
  id: number;
  code: string;
  name: string;
  from_station_id: number;
  to_station_id: number;
  distance_km: number;
  track_type: "single" | "double" | "multiple";
  max_planning_speed_kmph: number;
  min_running_minutes: number;
  headway_minutes: number;
  notes?: string | null;
  provenance: string;
  created_at: string;
  from_station?: Station | null;
  to_station?: Station | null;
}

export type ServiceType = "express" | "superfast" | "passenger" | "freight_study" | "emu";

export interface Train {
  id: number;
  train_number: string;
  name: string;
  service_type: ServiceType;
  frequency_type?: string;
  running_days_mask: string;
  default_rake_type?: string | null;
  notes?: string | null;
  provenance: string;
  created_at: string;
}

export type VersionStatus = "draft" | "in_review" | "published" | "archived";

export interface TimetableVersion {
  id: number;
  version_code: string;
  title: string;
  description?: string | null;
  status: VersionStatus;
  base_version_id?: number | null;
  effective_from?: string | null;
  effective_to?: string | null;
  planning_disclaimer: string;
  created_by_id?: number | null;
  reviewed_by_id?: number | null;
  review_notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ScheduleStop {
  id?: number;
  stop_sequence: number;
  station_id: number;
  section_id?: number | null;
  arrival_time: string | null;
  arrival_day_offset: number;
  departure_time: string | null;
  departure_day_offset: number;
  platform_number: string | null;
  min_halt_minutes: number;
  is_technical_halt: boolean;
  distance_km: number;
  remarks?: string | null;
  station_code?: string | null;
  station_name?: string | null;
  halt_minutes?: number | null;
  section_run_minutes?: number | null;
}

export interface TrainSchedule {
  id: number;
  version_id: number;
  train_id: number;
  train_number: string;
  train_name: string;
  service_type: ServiceType;
  running_days_mask: string;
  is_active: boolean;
  notes?: string | null;
  created_at: string;
  updated_at: string;
  stops: ScheduleStop[];
}

export interface ValidationIssue {
  severity: "error" | "warning" | "info";
  category: string;
  code: string;
  message: string;
  train_schedule_id?: number | null;
  train_number?: string | null;
  other_train_schedule_id?: number | null;
  other_train_number?: string | null;
  station_code?: string | null;
  section_code?: string | null;
  day_of_week?: string | null;
  details: Record<string, unknown>;
}

export interface ValidationReport {
  version_id: number;
  version_code: string;
  is_planning_valid: boolean;
  error_count: number;
  warning_count: number;
  disclaimer: string;
  issues: ValidationIssue[];
}

export interface VersionCompareStopDiff {
  station_code: string;
  station_name: string;
  change_type: "added" | "removed" | "modified" | "unchanged";
  from_arrival?: string | null;
  to_arrival?: string | null;
  from_departure?: string | null;
  to_departure?: string | null;
  arrival_shift_minutes?: number | null;
  departure_shift_minutes?: number | null;
  from_platform?: string | null;
  to_platform?: string | null;
}

export interface VersionCompareTrainDiff {
  train_number: string;
  train_name: string;
  change_type: "added" | "removed" | "modified" | "unchanged";
  from_running_days?: string | null;
  to_running_days?: string | null;
  stop_diffs: VersionCompareStopDiff[];
}

export interface VersionCompareReport {
  base_version_id: number;
  base_version_code: string;
  target_version_id: number;
  target_version_code: string;
  disclaimer: string;
  added_trains: number;
  removed_trains: number;
  modified_trains: number;
  unchanged_trains: number;
  train_diffs: VersionCompareTrainDiff[];
}

export interface StationBoardEntry {
  train_schedule_id: number;
  train_number: string;
  train_name: string;
  service_type: string;
  running_days_mask: string;
  stop_sequence: number;
  role_at_station: "origin" | "halt" | "destination";
  arrival_time: string | null;
  arrival_day_offset: number;
  departure_time: string | null;
  departure_day_offset: number;
  halt_minutes: number | null;
  platform_number: string | null;
  is_technical_halt: boolean;
  remarks?: string | null;
}

export interface StationBoardResponse {
  version_id: number;
  version_code: string;
  station: { id: number; code: string; name: string; platform_count: number };
  disclaimer: string;
  entries: StationBoardEntry[];
}

export interface CalendarTrainItem {
  train_schedule_id: number;
  train_number: string;
  train_name: string;
  service_type: string;
  origin_code: string;
  destination_code: string;
  origin_departure: string | null;
  dest_arrival: string | null;
  dest_day_offset: number;
}

export interface CalendarResponse {
  version_id: number;
  version_code: string;
  disclaimer: string;
  weekday_matrix: Record<string, CalendarTrainItem[]>;
  calendar_days: Array<{ date: string; weekday: string; trains: CalendarTrainItem[] }>;
}

export interface AuditLog {
  id: number;
  actor_email: string;
  action: string;
  entity_type: string;
  entity_id?: string | null;
  version_id?: number | null;
  summary: string;
  diff_json?: string | null;
  created_at: string;
}

export interface BulkImportResult {
  dry_run: boolean;
  imported_trains: number;
  imported_stops: number;
  errors: string[];
  warnings: string[];
  disclaimer: string;
}

export interface MasterBulkImportResult {
  dry_run: boolean;
  entity_type: "stations" | "trains";
  created_count: number;
  updated_count: number;
  errors: string[];
  warnings: string[];
}

export interface RailwayDivision {
  id: number;
  zone_id: number;
  code: string;
  name: string;
  headquarters: string;
}

export interface RailwayZone {
  id: number;
  code: string;
  name: string;
  headquarters: string;
  color_hex: string;
  provenance: string;
  divisions: RailwayDivision[];
  station_count: number;
  train_count: number;
}

export interface TrainCategory {
  id: number;
  code: string;
  name: string;
  group_name: string;
}

export interface StationPlatform {
  id: number;
  station_id: number;
  platform_label: string;
  platform_type: "main" | "loop" | "terminal" | "suburban";
  length_meters?: number | null;
  electrified?: boolean | null;
  line_info?: string | null;
  verification_status: "verified" | "unverified" | "user_entered";
  provenance: string;
}

export interface StationDetail {
  id: number;
  code: string;
  name: string;
  zone_label: string;
  state?: string | null;
  station_type: string;
  platform_count: number;
  track_gauge: string;
  electrification_status: string;
  provenance: string;
  platforms: StationPlatform[];
  aliases: string[];
}

export interface BetweenStationsTrainResult {
  train_schedule_id: number;
  train_number: string;
  train_name: string;
  service_type: string;
  frequency_type: string;
  running_days_mask: string;
  origin_station_code: string;
  origin_station_name: string;
  destination_station_code: string;
  destination_station_name: string;
  from_station_code: string;
  from_station_name: string;
  from_departure_time: string | null;
  from_departure_day_offset: number;
  from_platform: string | null;
  from_platform_status: string;
  from_is_stopping: boolean;
  to_station_code: string;
  to_station_name: string;
  to_arrival_time: string | null;
  to_arrival_day_offset: number;
  to_platform: string | null;
  to_platform_status: string;
  to_is_stopping: boolean;
  intermediate_stops_count: number;
  segment_distance_km: number;
  segment_duration_minutes: number | null;
  cancellation_status: string;
  live_status_label: string;
}

export interface BetweenStationsResponse {
  version_id: number;
  version_code: string;
  from_query: string;
  to_query: string;
  journey_date?: string | null;
  include_pass_through: boolean;
  total_results: number;
  results: BetweenStationsTrainResult[];
  notice: string;
}

export interface RailwayDistance {
  id: number;
  from_station_id: number;
  to_station_id: number;
  line_identifier: string;
  distance_km: number;
  is_route_reversal: boolean;
  source_name: string;
  from_station_code: string;
  from_station_name: string;
  to_station_code: string;
  to_station_name: string;
}

export interface OperationalEvent {
  id: number;
  version_id?: number | null;
  station_code?: string | null;
  station_name?: string | null;
  section_code?: string | null;
  primary_train_number: string;
  primary_train_name: string;
  secondary_train_number?: string | null;
  secondary_train_name?: string | null;
  event_type: string;
  scheduled_time?: string | null;
  primary_direction?: string | null;
  secondary_direction?: string | null;
  track_line_info?: string | null;
  source_name: string;
  verification_status: string;
}

export interface LiveTrainStatus {
  train_number: string;
  train_name: string;
  journey_date: string;
  current_station_code?: string | null;
  delay_minutes?: number | null;
  running_status: string;
  actual_platform?: string | null;
  source_provider: string;
  is_live_verified: boolean;
  notice: string;
}

export interface DataSource {
  id: number;
  name: string;
  provider_type: string;
  dataset_version: string;
  license_info: string;
  coverage_notes?: string | null;
  record_count: number;
  validation_status: string;
  last_synced_at?: string | null;
}

export interface DatasetCoverage {
  total_trains_imported: number;
  total_stations_imported: number;
  total_route_stops_imported: number;
  total_railway_sections_imported: number;
  total_platforms_verified: number;
  total_special_trains_imported: number;
  total_zones_loaded: number;
  total_divisions_loaded: number;
  missing_information_count: number;
  duplicate_records_count: number;
  last_successful_update?: string | null;
  dataset_version: string;
  coverage_notice: string;
}
