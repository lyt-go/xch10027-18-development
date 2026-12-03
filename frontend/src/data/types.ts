/** 海洋监测数据看板、赤潮预警、站点地图等前端组件的类型定义 */
export type DashboardData = {
  system: string
  version: string
  modules: number
  stations: number
  active_stations: number
  total_records: number
  red_tide_active: number
  deployed_equipment: number
  published_assessments: number
  active_voyages: number
  data_chains: Record<string, boolean>
  generated_at: string
}

export type StationMapData = {
  stations: StationMapItem[]
  total: number
}

export type StationMapItem = {
  station_id: number
  station_name: string
  station_code: string
  sea_area: string
  coords: string
  station_type: string
  status: string
  water_quality: number
  nutrient: number
  current: number
  meteo: number
  equipment: number
  plankton: number
  benthos: number
  sediment: number
  red_tide_risk: boolean
  data_completeness: string
}

export type RedTidePanelData = {
  active_count: number
  total_alerts: number
  risk_areas: RedTideArea[]
  overall_risk: string
}

export type RedTideArea = {
  area: string
  species: string
  density: string
  area_km2: string
  days: string
  quality_records: number
  nutrient_records: number
  severity: string
}

export type ChainData = {
  station: string
  quality_records: number
  nutrient_records: number
  red_tide_alerts: number
  risk_level: string
}

export type BioChainData = {
  area: string
  plankton: number
  benthos: number
  sediment: number
  biodiversity: number
  assessment: number
  avg_shannon: number
  health: string
}

export type HealthIndex = {
  station: string
  total_score: number
  grade: string
  breakdown: {
    water_quality: number
    nutrient: number
    biology: number
    pollution: number
  }
  data_records: number
}

export type OutlierData = {
  total_abnormal: number
  total_pending: number
  module_details: Record<string, {
    total: number
    abnormal: number
    pending: number
    anomaly_rate: string
  }>
  system_status: string
}

export type BiodiversityHotspot = {
  area: string
  shannon: number
  simpson: number
  species_count: number
  status: string
  plankton_records: number
  benthos_records: number
  health_score: number
  grade: string
}

export type PollutionRisk = {
  area: string
  pollution_types: string[]
  confirmed: number
  pending: number
  quality_records: number
  nutrient_records: number
  risk_level: string
}

export type EquipmentStatus = {
  total_equipment: number
  deployed: number
  with_calibration: number
  without_calibration: number
  calibration_coverage: string
  by_type: Record<string, number>
  calibration_summary: Record<string, number>
  equipment_list: {
    equipment_id: string
    type: string
    station: string
    status: string
    calibrations: number
    quality_data: number
    nutrient_data: number
    last_calibration?: string
  }[]
}

export type DependencyMap = {
  modules: string[]
  total_modules: number
  dependencies: Record<string, {
    provides_to: string[]
    depends_on: string[]
    role: string
  }>
}

/** 通用资源行：各业务模块字段不同，统一以宽松字典承载。 */
export type EntryRow = Record<string, any>

export type ActionResult = {
  ok: boolean
  message: string
  entry?: EntryRow | null
}

export type PageResult = {
  items: EntryRow[]
  total: number
  page: number
  size: number
}

export type OverviewResult = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}

export type ModuleMeta = {
  key: string
  name: string
  entity: string
  desc: string
  fields: string[]
  statuses: string[]
  actions: string[]
  hold: {
    action: string
    match_field: string
    source: string
    source_status: string
    message: string
  } | null
  actionTargets: Record<string, string>
  metrics: string[]
}

/** 可复采来源（污染复采签条领取入口）。 */
export type ClaimableSource = {
  pollution_id: number
  sea_area: string
  pollution_type: string
  suspected_source: string
  review_state: string
  active_slip_count: number
  claimable: boolean
}

/** 污染复采签条。 */
export type ResamplingSlip = EntryRow & {
  id: number
  source_label: string
  sea_area: string
  point: string
  time_window: string
  team: string
  operator: string
  status: string
  field_confirmed: boolean
  actual_source: string
  review_evidence: string
  materials: Array<Record<string, any>>
  handover: Record<string, any> | null
  history: Array<Record<string, any>>
}

/** 同点同窗改派申请。 */
export type ReassignRequest = EntryRow & {
  id: number
  slip_id: number
  point: string
  time_window: string
  origin_source: string
  target_source: string
  team: string
  operator: string
  reason: string
  status: string
  rival_confirmed: boolean
}

/** 评价报告取用的现场采样材料。 */
export type ReportMaterial = {
  slip_id: number
  point: string
  time_window: string
  executed_source: string
  origin_source: string
  reassigned: boolean
  sample_code: string
  material: string
  observed: string
  operator: string
  reported_at: string
  review_evidence: string
}