import { request } from './client'
import { moduleMeta } from '@/data/modules'
import type {
  ActionResult,
  ClaimableSource,
  EntryRow,
  OverviewResult,
  PageResult,
  ReassignRequest,
  ReportMaterial,
  ResamplingSlip,
} from '@/data/types'

export { moduleMeta }

export async function listEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<PageResult> {
  const query = new URLSearchParams(filters)
  query.set('size', '200')
  const items: EntryRow[] = []
  for (let page = 1; ; page++) {
    query.set('page', String(page))
    const response = await request(`/api/${key}?${query}`)
    if (!response.ok) throw new Error('业务数据读取失败')
    const result: PageResult = await response.json()
    items.push(...result.items)
    if (!result.items.length || items.length >= result.total) {
      return { ...result, items, total: items.length }
    }
  }
}

export async function createEntry(
  key: string,
  values: Record<string, string>,
): Promise<ActionResult> {
  const response = await request(`/api/${key}`, {
    method: 'POST',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

export async function runAction(
  key: string,
  id: number,
  action: string,
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}/actions`, {
    method: 'POST',
    body: JSON.stringify({ action }),
  })
  return await response.json()
}

export async function downloadEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<void> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}/export?${query}`)
  if (!response.ok) throw new Error('业务数据导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${key}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function loadOverview(): Promise<OverviewResult> {
  const response = await request('/api/overview')
  if (!response.ok) throw new Error('运营概览读取失败')
  return await response.json()
}

/** 海洋数据总览看板 */
export async function loadDashboard(): Promise<any> {
  const response = await request('/api/analysis/dashboard')
  if (!response.ok) throw new Error('数据看板读取失败')
  return await response.json()
}

/** 站点地图数据 */
export async function loadStationMap(): Promise<any> {
  const response = await request('/api/analysis/station-map')
  if (!response.ok) throw new Error('站点地图读取失败')
  return await response.json()
}

/** 赤潮预警面板 */
export async function loadRedTidePanel(): Promise<any> {
  const response = await request('/api/analysis/red-tide-panel')
  if (!response.ok) throw new Error('赤潮预警数据读取失败')
  return await response.json()
}

/** 跨模块数据链路查询 */
export async function loadCrossChain(endpoint: string, param: string): Promise<any> {
  const response = await request(`/api/analysis/chain/${endpoint}?${param}`)
  if (!response.ok) throw new Error('数据链路查询失败')
  return await response.json()
}

/** 设备与校准状态 */
export async function loadEquipmentStatus(): Promise<any> {
  const response = await request('/api/analysis/equipment-status')
  if (!response.ok) throw new Error('设备状态读取失败')
  return await response.json()
}

/** 栖息地总览 */
export async function loadHabitatOverview(): Promise<any> {
  const response = await request('/api/analysis/habitat-overview')
  if (!response.ok) throw new Error('栖息地数据读取失败')
  return await response.json()
}

// ── 污染复采调度 ──────────────────────────────────────────────────────────

async function postAction(path: string, payload: Record<string, unknown>): Promise<ActionResult> {
  const response = await request(path, { method: 'POST', body: JSON.stringify(payload) })
  return await response.json()
}

/** 筛出所选海域仍未经复核、可领取复采签条的来源（已排除/已复核不占点）。 */
export async function loadClaimableSources(seaArea: string): Promise<{
  sea_area: string
  total: number
  items: ClaimableSource[]
}> {
  const query = new URLSearchParams(seaArea ? { sea_area: seaArea } : {})
  const response = await request(`/api/resampling/claimable?${query}`)
  if (!response.ok) throw new Error('可复采来源读取失败')
  return await response.json()
}

export async function listResamplingSlips(): Promise<{ items: ResamplingSlip[]; total: number }> {
  const response = await request('/api/resampling/slips')
  if (!response.ok) throw new Error('复采签条读取失败')
  return await response.json()
}

export async function listReassignRequests(): Promise<{ items: ReassignRequest[]; total: number }> {
  const response = await request('/api/resampling/requests')
  if (!response.ok) throw new Error('改派申请读取失败')
  return await response.json()
}

export async function claimResamplingSlip(payload: {
  pollution_id: number
  point: string
  time_window: string
  team: string
  operator: string
}): Promise<ActionResult> {
  return postAction('/api/resampling/slips/claim', payload)
}

export async function confirmSlipField(slipId: number, operator: string): Promise<ActionResult> {
  return postAction(`/api/resampling/slips/${slipId}/confirm-field`, { operator })
}

export async function createReassignRequest(payload: {
  slip_id: number
  target_pollution_id: number
  team: string
  operator: string
  reason: string
}): Promise<ActionResult> {
  return postAction('/api/resampling/requests', payload)
}

export async function confirmReassignDispatch(requestId: number, operator: string): Promise<ActionResult> {
  return postAction(`/api/resampling/requests/${requestId}/dispatch`, { operator })
}

export async function decideReassignRequest(
  requestId: number,
  approve: boolean,
  operator: string,
  note = '',
): Promise<ActionResult> {
  return postAction(`/api/resampling/requests/${requestId}/decision`, { approve, operator, note })
}

export async function reportSlipMaterials(
  slipId: number,
  payload: { operator: string; material: string; sample_code: string; observed: string },
): Promise<ActionResult> {
  return postAction(`/api/resampling/slips/${slipId}/materials`, payload)
}

/** 评价报告按污染复采签条取实际回报的现场材料。 */
export async function loadReportMaterials(seaArea: string): Promise<{
  sea_area: string
  total: number
  materials: ReportMaterial[]
}> {
  const query = new URLSearchParams({ sea_area: seaArea })
  const response = await request(`/api/resampling/report-materials?${query}`)
  if (!response.ok) throw new Error('复采采样材料读取失败')
  return await response.json()
}

export type { EntryRow }