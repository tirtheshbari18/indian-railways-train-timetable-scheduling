import type {
  AuditLog,
  BetweenStationsResponse,
  BulkImportResult,
  CalendarResponse,
  DatasetCoverage,
  DataSource,
  LiveTrainStatus,
  MasterBulkImportResult,
  OperationalEvent,
  RailwayDistance,
  RailwayZone,
  ScheduleStop,
  Section,
  Station,
  StationBoardResponse,
  StationDetail,
  StationPlatform,
  TimetableVersion,
  Train,
  TrainCategory,
  TrainSchedule,
  User,
  UserRole,
  ValidationReport,
  VersionCompareReport,
  VersionStatus,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function getToken(): string | null {
  return localStorage.getItem("railplan_token");
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(options.headers || {});
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") {
        detail = data.detail;
      } else if (Array.isArray(data?.detail)) {
        detail = data.detail.map((d: { msg?: string; loc?: unknown[] }) => d.msg || JSON.stringify(d)).join("; ");
      }
    } catch {
      // ignore json parse failure
    }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

export const api = {
  login: (email: string, password: string) =>
    request<{ access_token: string; user: User }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => request<User>("/auth/me"),
  listUsers: () => request<User[]>("/users"),
  createUser: (payload: { email: string; full_name: string; password: string; role: UserRole }) =>
    request<User>("/users", { method: "POST", body: JSON.stringify(payload) }),
  updateUser: (id: number, payload: { full_name?: string; role?: UserRole; is_active?: boolean }) =>
    request<User>(`/users/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),

  listStations: () => request<Station[]>("/stations"),
  createStation: (payload: Omit<Station, "id" | "created_at">) =>
    request<Station>("/stations", { method: "POST", body: JSON.stringify(payload) }),
  updateStation: (id: number, payload: Partial<Station>) =>
    request<Station>(`/stations/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),

  listSections: () => request<Section[]>("/sections"),
  createSection: (payload: Omit<Section, "id" | "created_at" | "from_station" | "to_station">) =>
    request<Section>("/sections", { method: "POST", body: JSON.stringify(payload) }),
  updateSection: (id: number, payload: Partial<Section>) =>
    request<Section>(`/sections/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),

  listTrains: () => request<Train[]>("/trains"),
  createTrain: (payload: Omit<Train, "id" | "created_at">) =>
    request<Train>("/trains", { method: "POST", body: JSON.stringify(payload) }),

  listVersions: () => request<TimetableVersion[]>("/versions"),
  createVersion: (payload: {
    version_code: string;
    title: string;
    description?: string;
    effective_from?: string;
    effective_to?: string;
    clone_from_version_id?: number;
  }) => request<TimetableVersion>("/versions", { method: "POST", body: JSON.stringify(payload) }),
  changeVersionStatus: (id: number, status: VersionStatus, review_notes?: string) =>
    request<TimetableVersion>(`/versions/${id}/status`, {
      method: "POST",
      body: JSON.stringify({ status, review_notes }),
    }),

  listSchedules: (versionId: number) => request<TrainSchedule[]>(`/versions/${versionId}/schedules`),
  upsertSchedule: (
    versionId: number,
    payload: {
      train_id: number;
      running_days_mask: string;
      is_active: boolean;
      notes?: string | null;
      stops: ScheduleStop[];
    }
  ) =>
    request<TrainSchedule>(`/versions/${versionId}/schedules`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteSchedule: (versionId: number, scheduleId: number) =>
    request<void>(`/versions/${versionId}/schedules/${scheduleId}`, { method: "DELETE" }),

  getStationBoard: (versionId: number, stationId: number) =>
    request<StationBoardResponse>(`/versions/${versionId}/station-board/${stationId}`),
  getCalendar: (versionId: number, startDate?: string, days = 14) => {
    const params = new URLSearchParams({ days: String(days) });
    if (startDate) params.set("start_date", startDate);
    return request<CalendarResponse>(`/versions/${versionId}/calendar?${params.toString()}`);
  },
  validateVersion: (versionId: number, bufferMinutes = 5) =>
    request<ValidationReport>(`/versions/${versionId}/validate?platform_buffer_minutes=${bufferMinutes}`),
  compareVersions: (baseId: number, targetId: number) =>
    request<VersionCompareReport>(`/versions/compare?base_id=${baseId}&target_id=${targetId}`),
  listAuditLogs: (versionId?: number) =>
    request<AuditLog[]>(versionId ? `/audit-logs?version_id=${versionId}` : "/audit-logs"),

  importSchedules: (versionId: number, fmt: "csv" | "json", dryRun: boolean, file: File) => {
    const form = new FormData();
    form.append("fmt", fmt);
    form.append("dry_run", String(dryRun));
    form.append("file", file);
    return request<BulkImportResult>(`/versions/${versionId}/import`, {
      method: "POST",
      body: form,
    });
  },

  importMasterEntities: (
    entity: "stations" | "trains",
    fmt: "csv" | "json",
    dryRun: boolean,
    provenance: string,
    file: File
  ) => {
    const form = new FormData();
    form.append("fmt", fmt);
    form.append("dry_run", String(dryRun));
    form.append("provenance", provenance);
    form.append("file", file);
    return request<MasterBulkImportResult>(`/${entity}/import`, {
      method: "POST",
      body: form,
    });
  },

  listZones: () => request<RailwayZone[]>("/zones"),
  listCategories: () => request<TrainCategory[]>("/categories"),
  getStationDetail: (stationId: number) => request<StationDetail>(`/stations/${stationId}/detail`),
  upsertStationPlatform: (
    stationId: number,
    payload: Omit<StationPlatform, "id" | "station_id">
  ) =>
    request<StationPlatform>(`/stations/${stationId}/platforms`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  searchTrains: (params: { q?: string; service_type?: string; page?: number; page_size?: number }) => {
    const sp = new URLSearchParams();
    if (params.q) sp.set("q", params.q);
    if (params.service_type) sp.set("service_type", params.service_type);
    if (params.page) sp.set("page", String(params.page));
    if (params.page_size) sp.set("page_size", String(params.page_size));
    return request<{ total: number; page: number; page_size: number; items: Train[] }>(
      `/search/trains?${sp.toString()}`
    );
  },
  betweenStations: (params: {
    from_code: string;
    to_code: string;
    version_id?: number;
    journey_date?: string;
    include_pass_through?: boolean;
  }) => {
    const sp = new URLSearchParams({
      from_code: params.from_code,
      to_code: params.to_code,
      include_pass_through: String(Boolean(params.include_pass_through)),
    });
    if (params.version_id) sp.set("version_id", String(params.version_id));
    if (params.journey_date) sp.set("journey_date", params.journey_date);
    return request<BetweenStationsResponse>(`/search/between-stations?${sp.toString()}`);
  },
  listDistances: () => request<RailwayDistance[]>("/distances"),
  createDistance: (payload: {
    from_station_id: number;
    to_station_id: number;
    line_identifier: string;
    distance_km: number;
    is_route_reversal: boolean;
    source_name: string;
  }) => request<RailwayDistance>("/distances", { method: "POST", body: JSON.stringify(payload) }),
  listOperations: (versionId?: number) =>
    request<OperationalEvent[]>(versionId ? `/operations?version_id=${versionId}` : "/operations"),
  analyzeOperations: (versionId: number) =>
    request<OperationalEvent[]>(`/operations/analyze/${versionId}`, { method: "POST" }),
  getLiveStatus: (trainNumber: string, journeyDate?: string) =>
    request<LiveTrainStatus>(
      journeyDate
        ? `/live-status/${encodeURIComponent(trainNumber)}?journey_date=${journeyDate}`
        : `/live-status/${encodeURIComponent(trainNumber)}`
    ),
  listDataSources: () => request<DataSource[]>("/data-sources"),
  getCoverage: () => request<DatasetCoverage>("/coverage"),

  downloadFile: async (path: string, filename: string) => {
    const token = getToken();
    const res = await fetch(`${API_BASE}${path}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) {
      throw new ApiError(res.status, `Download failed (HTTP ${res.status})`);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },
};
