export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function apiRequest<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const method = (init.method ?? "GET").toUpperCase();
  const headers = new Headers(init.headers);
  if (init.body && !headers.has("Content-Type"))
    headers.set("Content-Type", "application/json");
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    const csrfResponse = await fetch("/api/v1/auth/csrf", {
      credentials: "include",
    });
    if (!csrfResponse.ok)
      throw new ApiError(
        csrfResponse.status,
        "Could not establish a secure request token.",
      );
    const csrf = (await csrfResponse.json()) as { csrf_token: string };
    headers.set("X-CSRF-Token", csrf.csrf_token);
  }
  const response = await fetch(`/api/v1${path}`, {
    ...init,
    method,
    headers,
    credentials: "include",
  });
  if (response.status === 204) return undefined as T;
  const contentType = response.headers.get("content-type") ?? "";
  const body = contentType.includes("application/json")
    ? await response.json()
    : null;
  if (!response.ok) {
    const detail =
      typeof body?.detail === "string"
        ? body.detail
        : "The service could not complete the request.";
    if (
      response.status === 401 &&
      path !== "/auth/login" &&
      path !== "/auth/me"
    ) {
      window.dispatchEvent(new CustomEvent("aquasentinel:session-expired"));
    }
    throw new ApiError(response.status, detail);
  }
  return body as T;
}

export const api = {
  me: () => apiRequest<UserSummary>("/auth/me"),
  login: (email: string, password: string) =>
    apiRequest<LoginResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  logout: () => apiRequest<void>("/auth/logout", { method: "POST" }),
  changePassword: (current_password: string, new_password: string) =>
    apiRequest<LoginResponse>("/auth/password", {
      method: "POST",
      body: JSON.stringify({ current_password, new_password }),
    }),
  dashboard: (periodHours = 24) =>
    apiRequest<DashboardSummary>(
      `/dashboard/summary?period_hours=${periodHours}`,
    ),
  devices: () => apiRequest<DeviceSummary[]>("/devices"),
  device: (id: string) =>
    apiRequest<DeviceSummary>(`/devices/${encodeURIComponent(id)}`),
  health: (id: string) =>
    apiRequest<DeviceHealth>(`/devices/${encodeURIComponent(id)}/health`),
  readings: (params: URLSearchParams) =>
    apiRequest<Reading[]>(`/readings?${params.toString()}`),
  stations: () => apiRequest<Station[]>("/stations"),
  stationsGeoJson: (params: URLSearchParams) =>
    apiRequest<StationFeatureCollection>(
      "/geospatial/stations?" + params.toString(),
    ),
  studyAreas: (activeOnly = false) =>
    apiRequest<StudyArea[]>("/study-areas?active_only=" + activeOnly),
  importStudyArea: (payload: StudyAreaImport) =>
    apiRequest<StudyArea>("/study-areas/import", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  setStudyAreaActive: (id: string, active: boolean) =>
    apiRequest<StudyArea>("/study-areas/" + id + "/active?active=" + active, {
      method: "PATCH",
    }),
  verifyStudyArea: (id: string, verification_method: string, notes?: string) =>
    apiRequest<StudyArea>("/study-areas/" + id + "/verify", {
      method: "POST",
      body: JSON.stringify({ verification_method, notes }),
    }),
  updateStation: (id: string, payload: Record<string, unknown>) =>
    apiRequest<Station>("/stations/" + id, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  verifyStationCoordinates: (
    id: string,
    payload: {
      source: string;
      source_url?: string;
      method: string;
      notes?: string;
    },
  ) =>
    apiRequest<{ station_id: string; coordinate_verification_status: string }>(
      "/stations/" + id + "/verify-coordinates",
      { method: "POST", body: JSON.stringify(payload) },
    ),
  satelliteStatus: () =>
    apiRequest<SatelliteStatus>("/satellite/catalog/status"),
  satelliteCollections: () =>
    apiRequest<SatelliteCollection[]>("/satellite/collections"),
  satelliteCollection: (id: string) =>
    apiRequest<SatelliteCollection>(
      `/satellite/collections/${encodeURIComponent(id)}`,
    ),
  satelliteSearch: (payload: SatelliteSearchRequest) =>
    apiRequest<SatelliteSearchResult>("/satellite/search", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  satelliteSearchHistory: () =>
    apiRequest<SatelliteSearchHistoryItem[]>("/satellite/searches"),
  satelliteSearchResult: (id: string) =>
    apiRequest<SatelliteSearchResult>(
      `/satellite/searches/${encodeURIComponent(id)}`,
    ),
  satelliteSearchPage: (id: string, page: number) =>
    apiRequest<SatelliteSearchResult>(
      `/satellite/searches/${encodeURIComponent(id)}/pages/${page}`,
    ),
  satelliteProduct: (collection: string, item: string) =>
    apiRequest<SatelliteProduct>(
      `/satellite/products/${encodeURIComponent(collection)}/${encodeURIComponent(item)}`,
    ),
  indicators: () => apiRequest<IndicatorSummary[]>("/indicators"),
  processingJobs: () =>
    apiRequest<ProcessingJobSummary[]>("/processing/jobs?limit=100"),
  submitProcessingJob: (payload: ProcessingJobRequest) =>
    apiRequest<ProcessingJobSummary>("/processing/jobs", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  cancelProcessingJob: (id: string) =>
    apiRequest<ProcessingJobSummary>(
      `/processing/jobs/${encodeURIComponent(id)}/cancel`,
      { method: "POST" },
    ),
  rasterAssets: () => apiRequest<RasterAssetSummary[]>("/rasters?limit=200"),
  environmentalDatasets: () =>
    apiRequest<EnvironmentalDatasetSummary[]>(
      "/environmental-datasets?limit=200",
    ),
  environmentalSources: () =>
    apiRequest<EnvironmentalSourceSummary[]>("/environmental-datasets/sources"),
  queueChirpsMonth: (year: number, month: number) =>
    apiRequest<ProcessingJobSummary>("/environmental-datasets/chirps/monthly", {
      method: "POST",
      body: JSON.stringify({ year, month }),
    }),
  environmentalReadiness: () =>
    apiRequest<EnvironmentalReadiness>("/assessments/readiness"),
  assessmentMethods: () =>
    apiRequest<AssessmentMethod[]>("/assessments/methods"),
  assessmentRuns: () => apiRequest<AssessmentRun[]>("/assessments/runs"),
  createAssessment: (aoi: Record<string, unknown>) =>
    apiRequest<AssessmentRun>("/assessments/runs", {
      method: "POST",
      body: JSON.stringify({ aoi }),
    }),
  samplingSites: () => apiRequest<SamplingSite[]>("/field/sites"),
  createSamplingSite: (payload: Record<string, unknown>) =>
    apiRequest<SamplingSite>("/field/sites", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  fieldSamples: () => apiRequest<FieldSample[]>("/field/samples"),
  createFieldSample: (payload: Record<string, unknown>) =>
    apiRequest<FieldSample>("/field/samples", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  labResults: () => apiRequest<LabResult[]>("/field/lab-results"),
  createLabResult: (payload: Record<string, unknown>) =>
    apiRequest<LabResult>("/field/lab-results", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  previewFieldImport: (csv: string) =>
    apiRequest<Record<string, unknown>>("/field/imports/preview", {
      method: "POST",
      headers: { "Content-Type": "text/csv" },
      body: csv,
    }),
  commitFieldImport: (importId: string) =>
    apiRequest<Record<string, unknown>>("/field/imports/commit", {
      method: "POST",
      body: JSON.stringify({ import_id: importId }),
    }),
  createSamplingPlan: (payload: Record<string, unknown>) =>
    apiRequest<SamplingPlan>("/sampling-plans", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  generateSamplingPlan: (id: string) =>
    apiRequest<SamplingPlanResult>(
      `/sampling-plans/${encodeURIComponent(id)}/generate`,
      { method: "POST" },
    ),
  samplingPlans: () => apiRequest<SamplingPlan[]>("/sampling-plans"),
  samplingCandidates: (id: string) =>
    apiRequest<SamplingCandidate[]>(
      `/sampling-plans/${encodeURIComponent(id)}/candidates`,
    ),
  updateCandidate: (
    planId: string,
    candidateId: string,
    payload: Record<string, string>,
  ) =>
    apiRequest<Record<string, unknown>>(
      `/sampling-plans/${encodeURIComponent(planId)}/candidates/${encodeURIComponent(candidateId)}`,
      { method: "PATCH", body: JSON.stringify(payload) },
    ),
  aiStatus: () =>
    apiRequest<{ provider: string; available: boolean; reason: string | null }>(
      "/ai/status",
    ),
  importEnvironmentalRaster: (file: File, metadata: Record<string, string>) => {
    const query = new URLSearchParams(metadata);
    return apiRequest<EnvironmentalDatasetSummary>(
      `/environmental-datasets/import?${query}`,
      {
        method: "POST",
        headers: { "Content-Type": "image/tiff" },
        body: file,
      },
    );
  },
  provisionDevice: (payload: Record<string, unknown>) =>
    apiRequest<ProvisionedDevice>("/admin/devices", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateDevice: (id: string, payload: Record<string, unknown>) =>
    apiRequest<DeviceSummary>(`/admin/devices/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  rotateDeviceToken: (id: string) =>
    apiRequest<ProvisionedDevice>(
      `/admin/devices/${encodeURIComponent(id)}/token/rotate`,
      { method: "POST" },
    ),
  revokeDeviceToken: (id: string) =>
    apiRequest<void>(`/admin/devices/${encodeURIComponent(id)}/token/revoke`, {
      method: "POST",
    }),
  users: () => apiRequest<UserSummary[]>("/auth/users"),
  createUser: (payload: { email: string; full_name: string; role: UserRole }) =>
    apiRequest<CreatedUser>("/auth/users", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateUser: (id: string, payload: { role?: UserRole; is_active?: boolean }) =>
    apiRequest<UserSummary>(`/auth/users/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
};

export type SatelliteStatus = {
  available: boolean;
  provider: string;
  endpoint: string;
  stac_version?: string | null;
  catalogue_id?: string | null;
};
export type SatelliteCollection = {
  id: string;
  title?: string;
  description?: string;
  license?: string;
  extent?: unknown;
  summaries?: Record<string, unknown>;
  stac_version?: string;
  queryables?: Record<
    string,
    { type?: string; title?: string; description?: string; enum?: unknown[] }
  >;
};
export type SatelliteSearchRequest = {
  collection_ids: string[];
  area_source: "active_study_area" | "viewport" | "temporary_geojson";
  study_area_id?: string;
  bbox?: number[];
  geometry?: GeoJSON.Geometry;
  start: string;
  end: string;
  limit: number;
  filters: Record<string, string | number>;
};
export type SatelliteProduct = {
  id: string;
  provider: string;
  external_item_id: string;
  collection_id: string;
  title: string | null;
  acquired_at: string | null;
  geometry: GeoJSON.Geometry | null;
  geometry_status: "valid" | "missing" | "invalid";
  bbox: number[] | null;
  platform: string | null;
  product_type: string | null;
  cloud_cover: number | null;
  item_url: string | null;
  normalized_metadata: Record<string, unknown>;
  source_metadata: Record<string, unknown>;
  first_discovered_at: string;
  last_refreshed_at: string;
};
export type SatelliteSearchResult = {
  search_id: string;
  products: SatelliteProduct[];
  result_count: number;
  discovered_count: number;
  geometry_count: number;
  downloaded_count: number;
  page: number;
  next_page_available: boolean;
  provider_version: string | null;
  searched_at: string;
  search_area_source: string;
  search_area_status: string | null;
  search_area_geometry: GeoJSON.Geometry;
};
export type SatelliteSearchHistoryItem = {
  search_id: string;
  collection_ids: string[];
  area_source: string;
  area_snapshot: Record<string, unknown>;
  datetime: string;
  filters: Record<string, unknown>;
  result_count: number;
  discovered_count: number;
  geometry_count: number;
  downloaded_count: number;
  status: string;
  searched_at: string;
  next_page_available: boolean;
};

export type UserRole = "admin" | "operator" | "viewer";
export type UserSummary = {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  must_change_password: boolean;
  last_login_at: string | null;
};
export type LoginResponse = {
  user: UserSummary;
  must_change_password: boolean;
};
export type CreatedUser = UserSummary & { temporary_password: string };
export type DeviceSummary = {
  id: string;
  device_id: string;
  device_name: string | null;
  hardware_model: string | null;
  firmware_version: string | null;
  sample_source: string;
  status: string;
  station_id: string | null;
  first_seen_at: string | null;
  last_seen_at: string | null;
  last_ip: string | null;
};
export type ProvisionedDevice = DeviceSummary & { device_token: string };
export type DeviceHealth = {
  device_id: string;
  status:
    | "online"
    | "stale"
    | "offline"
    | "never_connected"
    | "disabled"
    | "inactive";
  last_seen_at: string | null;
  seconds_since_contact: number | null;
  last_ip: string | null;
  latest_sequence: number | null;
  latest_received_at: string | null;
  wifi_rssi_dbm: number | null;
};
export type Reading = {
  id: string;
  device_id: string;
  station_id: string | null;
  boot_id: string;
  sequence: number;
  sampled_at_utc: string | null;
  received_at_utc: string;
  tds_adc_raw: number;
  tds_probe_voltage_mv: number;
  water_temp_c: number | null;
  temperature_valid: boolean;
  calibration_status: string;
  source: "demo_sample" | "field_sample" | "laboratory_sample" | "simulated";
  wifi_rssi_dbm: number | null;
};
export type Station = {
  id: string;
  station_code: string;
  name: string;
  coordinate_verification_status: string;
  longitude?: number | null;
  latitude?: number | null;
  coordinate_source?: string | null;
  coordinate_source_url?: string | null;
  coordinate_verification_notes?: string | null;
  device_ids?: string[];
};
export type StationFeatureProperties = {
  station_id: string;
  station_code: string;
  name: string;
  coordinate_verification_status: "verified" | "unverified" | "not_applicable";
  coordinate_source: string | null;
  device_count: number;
  device_status: string;
  devices: Array<{
    device_id: string;
    status: string;
    firmware_version: string | null;
    last_seen_at: string | null;
  }>;
  latest_observation_at_utc: string | null;
  latest_tds_probe_voltage_mv: number | null;
  latest_water_temp_c: number | null;
  latest_temperature_valid: boolean | null;
  latest_sample_source: Reading["source"] | null;
};
export type StationFeatureCollection = {
  type: "FeatureCollection";
  features: Array<{
    type: "Feature";
    id: string;
    geometry: { type: "Point"; coordinates: [number, number] };
    properties: StationFeatureProperties;
  }>;
  limit: number;
  offset: number;
};
export type StudyAreaImport = {
  name: string;
  slug: string;
  description?: string;
  source_name: string;
  source_publisher: string;
  source_url?: string;
  source_accessed_at?: string;
  licence: string;
  processing_method: string;
  verification_status: "draft" | "provisional";
  geojson: Record<string, unknown>;
};
export type StudyArea = {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  geometry: { type: "MultiPolygon"; coordinates: number[][][][] };
  boundary_type: string;
  source_name: string;
  source_publisher: string;
  source_url: string | null;
  source_accessed_at: string | null;
  licence: string;
  processing_method: string;
  verification_status: "draft" | "provisional" | "verified";
  verification_method: string | null;
  verification_notes: string | null;
  is_active: boolean;
  verified_at: string | null;
  created_at: string;
  updated_at: string;
};
export type DashboardDevice = DeviceSummary & {
  status: DeviceHealth["status"];
  seconds_since_contact: number | null;
  latest_received_at: string | null;
  latest_temperature_c: number | null;
  latest_probe_voltage_mv: number | null;
};
export type DashboardSummary = {
  generated_at_utc: string;
  period_start_utc: string;
  period_hours: number;
  reading_count: number;
  latest_reading_at_utc: string | null;
  device_counts: {
    registered: number;
    online: number;
    stale: number;
    offline: number;
    never_connected: number;
    disabled: number;
  };
  devices: DashboardDevice[];
  recent_readings: Reading[];
  platform_counts: {
    satellite_products: number;
    active_processing_jobs: number;
    completed_processing_jobs: number;
    failed_processing_jobs: number;
    raster_assets: number;
    environmental_datasets: number;
    verified_sampling_sites: number;
    field_samples: number;
    groundwater_levels: number;
    assessment_runs: number;
    sampling_candidates: number;
    configured_study_areas: number;
    verified_study_areas: number;
  };
  recent_activity: {
    kind: string;
    title: string;
    status: string | null;
    created_at_utc: string | null;
    id: string;
    href: string;
  }[];
};

export type ProcessingJobSummary = {
  id: string;
  catalogue_product_id: string | null;
  catalogue_search_id: string | null;
  processing_type: string;
  requested_outputs: string[];
  parameters: Record<string, unknown>;
  status:
    | "queued"
    | "downloading"
    | "validating"
    | "preprocessing"
    | "calculating"
    | "publishing"
    | "succeeded"
    | "failed"
    | "cancelled"
    | "blocked_dependency";
  progress_percent: number;
  current_stage: string;
  attempt_count: number;
  retry_limit: number;
  warnings: unknown[];
  report: Record<string, unknown>;
  error_category: string | null;
  error_detail: string | null;
  submitted_by_user_id: string;
  aoi_snapshot: Record<string, unknown>;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  last_heartbeat_at: string | null;
  cancellation_requested_at: string | null;
};

export type ProcessingJobRequest = {
  product_id: string;
  search_id: string;
  requested_outputs: string[];
  parameters?: Record<string, unknown>;
};

export type IndicatorSummary = {
  indicator_id: string;
  name: string;
  description: string;
  formula: string | null;
  input_bands: string[];
  units: string;
  native_input_resolutions_m: Record<string, number> | null;
  output_resolution_m: number | null;
  valid_range: number[] | null;
  limitations: string;
};

export type RasterAssetSummary = {
  id: string;
  processing_job_id: string | null;
  dataset_type: string;
  indicator_id: string;
  asset_role: string;
  file_format: string;
  file_size_bytes: number;
  crs_epsg: number | null;
  resolution_x: number | null;
  resolution_y: number | null;
  bbox: number[] | null;
  nodata_value: number | null;
  band_metadata: unknown[];
  statistics: Record<string, unknown>;
  quality_metadata: Record<string, unknown>;
  provenance: Record<string, unknown>;
  created_at: string;
};

export type EnvironmentalDatasetSummary = {
  id: string;
  dataset_type: string;
  name: string;
  source_name: string;
  source_url: string | null;
  source_version: string | null;
  licence: string;
  source_accessed_at: string;
  acquisition_period: string | null;
  native_resolution: string | null;
  crs: string;
  units: string | null;
  file_size_bytes: number;
  checksum_sha256: string;
  metadata: Record<string, unknown>;
  created_at: string;
};

export type EnvironmentalSourceSummary = {
  source_id: string;
  name: string;
  dataset_type: string;
  source_url: string;
  native_resolution: string;
  units: string;
  access_method: string;
  credentials_required_for_automated_download: boolean;
  source_adapter_available: boolean;
  limitations: string;
};

export type EnvironmentalReadiness = {
  items: {
    id: string;
    label: string;
    status: string;
    detail: string;
    count?: number;
  }[];
  galdit: {
    status: string;
    missing_factors: string[];
    factor_availability: Record<string, boolean>;
    note: string;
  };
  known_limitations: string[];
  confidence: null;
};
export type AssessmentMethod = {
  method_id: string;
  version: string;
  name: string;
  weights: Record<string, number>;
  rating_classes: Record<string, unknown>;
  approval_status: string;
  execution_allowed: boolean;
  reason: string;
};
export type AssessmentRun = {
  id: string;
  status: string;
  stage?: string;
  created_at?: string;
  readiness?: EnvironmentalReadiness;
  parameters?: Record<string, unknown>;
  validation_status?: string;
};
export type SamplingSite = {
  id: string;
  site_code: string;
  name: string;
  site_type: string;
  coordinate_status: string;
  aquifer_type: string | null;
  total_depth_m: number | null;
  is_active: boolean;
};
export type FieldSample = {
  id: string;
  sample_code: string;
  site_id: string;
  sample_medium: string;
  collected_at: string;
  quality_status: string;
  campaign: string | null;
};
export type LabResult = {
  id: string;
  sample_id: string;
  parameter_code: string;
  parameter_name: string;
  value: number | null;
  reported_value: string | null;
  unit: string;
  detection_limit: number | null;
  qualifier: string | null;
  laboratory: string | null;
};
export type SamplingPlan = {
  id: string;
  version: number;
  method: string;
  status: string;
  parameters?: Record<string, unknown>;
  aoi_snapshot?: Record<string, unknown>;
};
export type SamplingPlanResult = {
  plan_id: string;
  status: string;
  projection_epsg?: number;
  candidates?: {
    id: string;
    rank: number;
    longitude: number | null;
    explanation: string;
    status: string;
  }[];
  limitations?: string[];
};
export type SamplingCandidate = {
  id: string;
  rank: number;
  geometry: { type: string; coordinates: [number, number] };
  candidate_type: string;
  nearest_verified_site_distance_m: number | null;
  criteria: Record<string, unknown>;
  explanation: string;
  limitations: string[];
  required_field_actions: string[];
  status: string;
};
