<template>
  <section class="resampling-panel" data-testid="resampling-panel">
    <h3 class="dash-title">污染复采调度（潮沟3号点复采签条）</h3>
    <p class="panel-hint">
      只把所选海域仍<b>未经复核</b>的来源列为可领取；已排除的邻段油迹、已复核来源不占点。
      同一复采点同一时段只允许一张有效签条，改派未定稿时签条冻结待调度裁决。
    </p>

    <form class="claim-filter" @submit.prevent="reloadAll">
      <label class="filter-item">
        <span>所属海域</span>
        <input v-model="seaArea" data-testid="resampling-sea-area" placeholder="如：潮沟监测段" />
      </label>
      <button class="btn primary" data-testid="resampling-query" type="submit">筛选可复采来源</button>
      <button class="btn ghost" type="button" @click="reloadAll">刷新签条与申请</button>
      <span class="panel-msg" :class="{ error: !!errorMessage }">{{ errorMessage || infoMessage }}</span>
    </form>

    <!-- 可复采来源 -->
    <div class="block">
      <h4 class="block-title">可领取的未复核来源（{{ claimable.length }}）</h4>
      <table class="data-table compact">
        <thead>
          <tr>
            <th>排查记录</th><th>所属海域</th><th>污染类型</th><th>疑似来源</th>
            <th>复核状态</th><th>本海域有效签条</th><th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="src in claimable" :key="src.pollution_id" :data-testid="`claimable-${src.pollution_id}`">
            <td>#{{ src.pollution_id }}</td>
            <td>{{ src.sea_area }}</td>
            <td>{{ src.pollution_type }}</td>
            <td>{{ src.suspected_source }}</td>
            <td><span class="tag open">{{ src.review_state }}</span></td>
            <td>{{ src.active_slip_count }}</td>
            <td>
              <button class="link" data-testid="open-claim" type="button" @click="openClaim(src)">
                领取复采签条
              </button>
            </td>
          </tr>
          <tr v-if="!claimable.length">
            <td colspan="7" class="empty-state">该海域没有未经复核的可复采来源</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 复采签条 -->
    <div class="block">
      <h4 class="block-title">污染复采签条（{{ slips.length }}）</h4>
      <table class="data-table compact">
        <thead>
          <tr>
            <th>签条</th><th>复采点/时段</th><th>来源（实际复查）</th><th>班组/操作人</th>
            <th>状态</th><th>出现场</th><th>交接</th><th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="slip in slips" :key="slip.id" :data-testid="`slip-${slip.id}`" :data-status="slip.status">
            <td>#{{ slip.id }}</td>
            <td>{{ slip.point }}<br /><small>{{ slip.time_window }}</small></td>
            <td>
              <strong>{{ slip.actual_source }}</strong>
              <small v-if="slip.handover" class="muted">（原：{{ slip.handover.from_source }}）</small>
            </td>
            <td>{{ slip.team }}<br /><small>{{ slip.operator }}</small></td>
            <td><span class="tag" :class="slipStatusClass(slip.status)">{{ slip.status }}</span></td>
            <td>{{ slip.field_confirmed ? '已确认' : '未确认' }}</td>
            <td>
              <span v-if="slip.handover" class="tag handover">
                {{ slip.id === slip.handover.from_slip ? '已撤回→#' + slip.handover.successor_slip : '承接#' + slip.handover.from_slip }}
              </span>
              <span v-else>—</span>
            </td>
            <td class="row-actions">
              <button
                v-if="canConfirmField(slip)"
                class="link"
                type="button"
                data-testid="confirm-field"
                @click="openConfirmField(slip)"
              >出现场确认</button>
              <button
                v-if="canReassign(slip)"
                class="link"
                type="button"
                data-testid="open-reassign"
                @click="openReassign(slip)"
              >同点同窗改派</button>
              <button
                v-if="canReport(slip)"
                class="link"
                type="button"
                data-testid="open-materials"
                @click="openMaterials(slip)"
              >回报采样材料</button>
              <button class="link" type="button" @click="toggleHistory(slip.id)">
                {{ expanded === slip.id ? '收起轨迹' : '调度轨迹' }}
              </button>
            </td>
          </tr>
          <tr v-if="!slips.length">
            <td colspan="8" class="empty-state">尚未领取复采签条</td>
          </tr>
        </tbody>
      </table>
      <ul v-if="expanded" class="history-list" data-testid="slip-history">
        <li v-for="(h, idx) in historyOf(expanded)" :key="idx">
          <b>{{ h.action }}</b> · {{ h.operator }} · {{ h.detail }}
        </li>
      </ul>
    </div>

    <!-- 改派申请 -->
    <div class="block">
      <h4 class="block-title">改派申请（{{ requests.length }}）</h4>
      <table class="data-table compact">
        <thead>
          <tr>
            <th>申请</th><th>同点同窗</th><th>原来源 → 目标来源</th><th>申请班组</th>
            <th>交汇/改派原因</th><th>状态</th><th>两班确认</th><th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="req in requests" :key="req.id" :data-testid="`request-${req.id}`" :data-status="req.status">
            <td>#{{ req.id }}<br /><small>签条 #{{ req.slip_id }}</small></td>
            <td>{{ req.point }}<br /><small>{{ req.time_window }}</small></td>
            <td>{{ req.origin_source }}<br />→ <strong>{{ req.target_source }}</strong></td>
            <td>{{ req.team }}<br /><small>{{ req.operator }}</small></td>
            <td class="reason-cell">{{ req.reason }}</td>
            <td><span class="tag" :class="requestStatusClass(req.status)">{{ req.status }}</span></td>
            <td>{{ req.rival_confirmed ? '另一班已确认出动' : '未确认' }}</td>
            <td class="row-actions">
              <button
                v-if="req.status === '待裁决'"
                class="link"
                type="button"
                data-testid="reassign-dispatch"
                @click="openDispatch(req)"
              >改派任务确认出动</button>
              <button
                v-if="req.status === '待裁决'"
                class="link"
                type="button"
                data-testid="reassign-approve"
                @click="openDecision(req, true)"
              >接纳改派</button>
              <button
                v-if="req.status === '待裁决'"
                class="link danger"
                type="button"
                data-testid="reassign-reject"
                @click="openDecision(req, false)"
              >驳回</button>
              <span v-else class="muted">已定稿</span>
            </td>
          </tr>
          <tr v-if="!requests.length">
            <td colspan="8" class="empty-state">暂无改派申请</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 通用操作弹窗 -->
    <div v-if="modal.kind" class="modal-backdrop" data-testid="resampling-modal">
      <form class="modal" @submit.prevent="submitModal">
        <h3>{{ modal.title }}</h3>
        <p v-if="modal.desc" class="modal-desc">{{ modal.desc }}</p>
        <label v-for="field in modalFields" :key="field.key" class="create-field">
          <span>{{ field.label }}</span>
          <textarea
            v-if="field.multiline"
            v-model="form[field.key]"
            :data-testid="`modal-${field.key}`"
            rows="3"
            :required="field.required"
          />
          <input
            v-else
            v-model="form[field.key]"
            :data-testid="`modal-${field.key}`"
            :required="field.required"
          />
        </label>
        <p v-if="modalError" class="error-text">{{ modalError }}</p>
        <div class="page-actions">
          <button class="btn" type="button" @click="closeModal">取消</button>
          <button class="btn primary" data-testid="modal-submit" type="submit">确认提交</button>
        </div>
      </form>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'

import {
  claimResamplingSlip,
  confirmReassignDispatch,
  confirmSlipField,
  createReassignRequest,
  decideReassignRequest,
  listReassignRequests,
  listResamplingSlips,
  loadClaimableSources,
  reportSlipMaterials,
} from '@/api/backend-service'
import type {
  ClaimableSource,
  ReassignRequest,
  ResamplingSlip,
} from '@/data/types'

type ModalKind = '' | 'claim' | 'confirmField' | 'reassign' | 'dispatch' | 'decision' | 'materials'

const seaArea = ref('潮沟监测段')
const claimable = ref<ClaimableSource[]>([])
const slips = ref<ResamplingSlip[]>([])
const requests = ref<ReassignRequest[]>([])
const errorMessage = ref('')
const infoMessage = ref('')
const expanded = ref<number | null>(null)

const modal = reactive<{
  kind: ModalKind
  title: string
  desc: string
  source: ClaimableSource | null
  slip: ResamplingSlip | null
  request: ReassignRequest | null
  approve: boolean
}>({ kind: '', title: '', desc: '', source: null, slip: null, request: null, approve: true })
const form = reactive<Record<string, string>>({})
const modalError = ref('')

const modalFields = ref<{ key: string; label: string; required: boolean; multiline?: boolean }[]>([])

function setMessage(ok: boolean, message: string) {
  errorMessage.value = ok ? '' : message
  infoMessage.value = ok ? message : ''
}

async function reloadAll() {
  errorMessage.value = ''
  try {
    const [claimRes, slipRes, reqRes] = await Promise.all([
      loadClaimableSources(seaArea.value.trim()),
      listResamplingSlips(),
      listReassignRequests(),
    ])
    claimable.value = claimRes.items
    slips.value = slipRes.items
    requests.value = reqRes.items
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '复采数据读取失败'
  }
}

function resetModal(
  kind: ModalKind,
  title: string,
  desc: string,
  fields: typeof modalFields.value,
  initial: Record<string, string>,
) {
  modal.kind = kind
  modal.title = title
  modal.desc = desc
  modal.source = null
  modal.slip = null
  modal.request = null
  modalFields.value = fields
  Object.keys(form).forEach((key) => delete form[key])
  Object.assign(form, initial)
  modalError.value = ''
}

function closeModal() {
  modal.kind = ''
  modalError.value = ''
}

const teamField = { key: 'team', label: '班组', required: true }
const operatorField = { key: 'operator', label: '操作人', required: true }

function openClaim(src: ClaimableSource) {
  resetModal(
    'claim',
    `领取复采签条：${src.suspected_source}`,
    `${src.sea_area} · ${src.pollution_type} · 复核状态：${src.review_state}`,
    [
      { key: 'point', label: '复采点', required: true },
      { key: 'time_window', label: '采样时段', required: true },
      teamField,
      operatorField,
    ],
    { point: '潮沟3号点', time_window: '', team: '', operator: '' },
  )
  modal.source = src
}

function canConfirmField(slip: ResamplingSlip): boolean {
  return !['已撤回', '已复核', '已采样'].includes(slip.status)
}

function openConfirmField(slip: ResamplingSlip) {
  resetModal(
    'confirmField',
    `签条 #${slip.id} 出现场确认`,
    `${slip.point} ${slip.time_window} · 实际来源「${slip.actual_source}」；若改派未定稿，签条将冻结待裁决`,
    [operatorField],
    { operator: slip.operator },
  )
  modal.slip = slip
}

function canReassign(slip: ResamplingSlip): boolean {
  if (['已撤回', '已复核'].includes(slip.status)) return false
  if (slip.materials?.length) return false
  return !requests.value.some((r) => r.slip_id === slip.id && r.status === '待裁决')
}

function openReassign(slip: ResamplingSlip) {
  const targets = claimable.value.filter((src) => src.suspected_source !== slip.source_label)
  resetModal(
    'reassign',
    `对签条 #${slip.id} 提交同点同窗改派`,
    `${slip.point} ${slip.time_window}，原来源「${slip.source_label}」`,
    [
      { key: 'target_pollution_id', label: `目标排查记录ID（可选：${targets.map((t) => `#${t.pollution_id} ${t.suspected_source}`).join('；') || '无'}）`, required: true },
      teamField,
      operatorField,
      { key: 'reason', label: '改派原因（写明交汇关系）', required: true, multiline: true },
    ],
    { target_pollution_id: '', team: '', operator: '', reason: '' },
  )
  modal.slip = slip
}

function canReport(slip: ResamplingSlip): boolean {
  return !['已撤回', '已复核'].includes(slip.status)
}

function openMaterials(slip: ResamplingSlip) {
  resetModal(
    'materials',
    `签条 #${slip.id} 回报现场采样材料`,
    `材料将归到实际执行来源「${slip.actual_source}」，供评价报告取证`,
    [
      { key: 'sample_code', label: '样品编号', required: true },
      { key: 'material', label: '采样材料', required: true, multiline: true },
      { key: 'observed', label: '现场观察', required: false, multiline: true },
      operatorField,
    ],
    { sample_code: '', material: '', observed: '', operator: slip.operator },
  )
  modal.slip = slip
}

function openDispatch(req: ReassignRequest) {
  resetModal(
    'dispatch',
    `改派申请 #${req.id} 确认出动`,
    `${req.team} 从改派任务确认出动，与原班出现场确认并存`,
    [operatorField],
    { operator: req.operator },
  )
  modal.request = req
}

function openDecision(req: ReassignRequest, approve: boolean) {
  resetModal(
    'decision',
    approve ? `接纳改派申请 #${req.id}` : `驳回改派申请 #${req.id}`,
    approve
      ? `出现场前接纳：原签条 #${req.slip_id} 撤回并留痕，接手签条落于「${req.target_source}」`
      : `驳回后原签条 #${req.slip_id} 解除冻结，继续按「${req.origin_source}」复查`,
    [
      operatorField,
      { key: 'note', label: '调度说明', required: false },
    ],
    { operator: '', note: '' },
  )
  modal.request = req
  modal.approve = approve
}

async function submitModal() {
  modalError.value = ''
  if (!modal.slip && !modal.source && !modal.request) return
  try {
    let result
    switch (modal.kind) {
      case 'claim':
        result = await claimResamplingSlip({
          pollution_id: modal.source!.pollution_id,
          point: form.point,
          time_window: form.time_window,
          team: form.team,
          operator: form.operator,
        })
        break
      case 'confirmField':
        result = await confirmSlipField(modal.slip!.id, form.operator)
        break
      case 'reassign':
        result = await createReassignRequest({
          slip_id: modal.slip!.id,
          target_pollution_id: Number(form.target_pollution_id),
          team: form.team,
          operator: form.operator,
          reason: form.reason,
        })
        break
      case 'dispatch':
        result = await confirmReassignDispatch(modal.request!.id, form.operator)
        break
      case 'decision':
        result = await decideReassignRequest(
          modal.request!.id,
          modal.approve,
          form.operator,
          form.note,
        )
        break
      case 'materials':
        result = await reportSlipMaterials(modal.slip!.id, {
          operator: form.operator,
          material: form.material,
          sample_code: form.sample_code,
          observed: form.observed,
        })
        break
      default:
        return
    }
    if (!result?.ok) {
      modalError.value = result?.message || '操作失败'
      return
    }
    closeModal()
    await reloadAll()
    setMessage(true, result.message)
  } catch (error) {
    modalError.value = error instanceof Error ? error.message : '操作失败'
  }
}

function slipStatusClass(status: string): string {
  if (status === '调度冻结') return 'locked'
  if (status === '已撤回') return 'withdrawn'
  if (status === '已采样') return 'sampled'
  if (status === '现场已确认') return 'confirmed'
  return 'dispatched'
}

function requestStatusClass(status: string): string {
  if (status === '已接纳') return 'sampled'
  if (status === '已驳回') return 'withdrawn'
  return 'locked'
}

function historyOf(id: number) {
  return slips.value.find((s) => s.id === id)?.history ?? []
}

function toggleHistory(id: number) {
  expanded.value = expanded.value === id ? null : id
}

onMounted(reloadAll)
</script>

<style scoped>
.resampling-panel {
  background: linear-gradient(135deg, #f3f8fb 0%, #f7fbfd 100%);
  border: 1px solid #bdd7ee;
  border-radius: 8px;
  padding: 16px;
  margin-bottom: 16px;
}
.panel-hint {
  font-size: 12px;
  color: #5d6d7e;
  margin: 0 0 12px;
  line-height: 1.6;
}
.claim-filter {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
  margin-bottom: 12px;
}
.filter-item span {
  font-size: 12px;
  color: #555;
  margin-right: 6px;
}
.filter-item input {
  padding: 5px 8px;
  border: 1px solid var(--border, #d5dbdb);
  border-radius: 6px;
}
.panel-msg { font-size: 12px; color: #1e8449; }
.panel-msg.error { color: #c0392b; }
.block {
  background: #fff;
  border-radius: 8px;
  padding: 10px 12px;
  margin-bottom: 12px;
  border: 1px solid #e5e8e8;
}
.block-title {
  margin: 0 0 8px;
  font-size: 13px;
  color: #1a5276;
}
.data-table.compact {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
}
.data-table.compact th,
.data-table.compact td {
  border: 1px solid #eef2f5;
  padding: 6px 8px;
  text-align: left;
  vertical-align: top;
}
.data-table.compact th {
  background: #f4f8fb;
  color: #2c3e50;
}
.tag {
  display: inline-block;
  padding: 1px 8px;
  border-radius: 10px;
  font-size: 11px;
  white-space: nowrap;
}
.tag.open { background: #e8f8f0; color: #1e8449; }
.tag.dispatched { background: #eaf2f8; color: #2471a3; }
.tag.confirmed { background: #fef9e7; color: #b9770e; }
.tag.locked { background: #fdebd0; color: #ca6f1e; }
.tag.withdrawn { background: #f2f3f4; color: #7f8c8d; }
.tag.sampled { background: #e8f8f0; color: #117a65; }
.tag.handover { background: #f5eef8; color: #7d3c98; }
.muted { color: #909497; }
.reason-cell { max-width: 220px; }
.row-actions {
  display: flex;
  flex-direction: column;
  gap: 4px;
  align-items: flex-start;
}
.link.danger { color: #c0392b; }
.history-list {
  margin: 8px 0 0;
  padding-left: 18px;
  font-size: 12px;
  color: #4d5656;
  line-height: 1.8;
}
.modal-desc {
  font-size: 12px;
  color: #5d6d7e;
  background: #f4f8fb;
  border-radius: 6px;
  padding: 8px 10px;
}
.create-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 10px;
  font-size: 13px;
}
.create-field input,
.create-field textarea {
  border: 1px solid #d5dbdb;
  border-radius: 6px;
  padding: 7px 9px;
  font-family: inherit;
}
.error-text { color: #c0392b; font-size: 12px; }
.empty-state { text-align: center; color: #909497; padding: 14px; }
</style>
