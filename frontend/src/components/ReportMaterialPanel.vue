<template>
  <section class="report-material-panel" data-testid="report-material-panel">
    <h3 class="dash-title">污染复采现场材料（按实际回报签条取证）</h3>
    <p class="panel-hint">
      评价证据只取用实际回报到污染复采签条的现场材料，并写明本次实际按哪个来源复查；
      改派承接的材料同时保留原来源与撤回签条轨迹。
    </p>
    <form class="material-filter" @submit.prevent="reload">
      <label class="filter-item">
        <span>评价海域</span>
        <input v-model="seaArea" data-testid="report-material-sea-area" placeholder="如：潮沟监测段" />
      </label>
      <button class="btn primary" data-testid="report-material-query" type="submit">查询采样材料</button>
      <span class="panel-msg" :class="{ error: !!errorMessage }">{{ errorMessage || `共 ${materials.length} 份实际回报材料` }}</span>
    </form>
    <table class="data-table compact">
      <thead>
        <tr>
          <th>签条</th><th>复采点/时段</th><th>样品编号</th><th>采样材料</th>
          <th>实际复查来源</th><th>改派轨迹</th><th>回报人/时间</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(mat, idx) in materials" :key="idx" :data-testid="`report-material-${idx}`">
          <td>#{{ mat.slip_id }}</td>
          <td>{{ mat.point }}<br /><small>{{ mat.time_window }}</small></td>
          <td>{{ mat.sample_code }}</td>
          <td class="material-cell">
            {{ mat.material }}
            <small v-if="mat.observed" class="observed">现场观察：{{ mat.observed }}</small>
          </td>
          <td>
            <strong>{{ mat.executed_source }}</strong>
            <span class="tag evidence">实际复查来源</span>
          </td>
          <td>
            <template v-if="mat.reassigned">
              <span class="tag handover">经改派承接</span>
              <small class="muted">原来源：{{ mat.origin_source }}</small>
            </template>
            <span v-else>—</span>
          </td>
          <td>{{ mat.operator }}<br /><small>{{ mat.reported_at }}</small></td>
        </tr>
        <tr v-if="!materials.length">
          <td colspan="7" class="empty-state">该海域暂无实际回报的复采采样材料</td>
        </tr>
      </tbody>
    </table>
    <ul v-if="materials.length" class="evidence-list">
      <li v-for="(mat, idx) in materials" :key="`e-${idx}`" class="evidence-item">
        <b>评价证据：</b>{{ mat.review_evidence }}
      </li>
    </ul>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { loadReportMaterials } from '@/api/backend-service'
import type { ReportMaterial } from '@/data/types'

const props = defineProps<{ defaultSeaArea?: string }>()

const seaArea = ref(props.defaultSeaArea || '潮沟监测段')
const materials = ref<ReportMaterial[]>([])
const errorMessage = ref('')

async function reload() {
  errorMessage.value = ''
  try {
    const result = await loadReportMaterials(seaArea.value.trim())
    materials.value = result.materials
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '采样材料读取失败'
  }
}

onMounted(reload)
</script>

<style scoped>
.report-material-panel {
  background: linear-gradient(135deg, #f4faf6 0%, #f8fcf9 100%);
  border: 1px solid #aed6bf;
  border-radius: 8px;
  padding: 16px;
  margin-bottom: 16px;
}
.dash-title {
  margin: 0 0 8px;
  font-size: 15px;
  color: #145a32;
  border-bottom: 2px solid #27ae60;
  padding-bottom: 6px;
}
.panel-hint {
  font-size: 12px;
  color: #5d6d7e;
  margin: 0 0 12px;
  line-height: 1.6;
}
.material-filter {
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
  border: 1px solid #d5dbdb;
  border-radius: 6px;
}
.panel-msg { font-size: 12px; color: #1e8449; }
.panel-msg.error { color: #c0392b; }
.data-table.compact {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
  background: #fff;
  border-radius: 8px;
  overflow: hidden;
}
.data-table.compact th,
.data-table.compact td {
  border: 1px solid #eef2f5;
  padding: 7px 9px;
  text-align: left;
  vertical-align: top;
}
.data-table.compact th {
  background: #eafaf1;
  color: #145a32;
}
.material-cell { max-width: 260px; line-height: 1.6; }
.observed { display: block; color: #7f8c8d; margin-top: 4px; }
.muted { color: #909497; }
.tag {
  display: inline-block;
  padding: 1px 8px;
  border-radius: 10px;
  font-size: 11px;
  white-space: nowrap;
}
.tag.evidence { background: #e8f8f0; color: #117a65; margin-left: 4px; }
.tag.handover { background: #f5eef8; color: #7d3c98; }
.evidence-list {
  margin: 12px 0 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.evidence-item {
  background: #fff;
  border-left: 3px solid #27ae60;
  border-radius: 4px;
  padding: 8px 10px;
  font-size: 12px;
  color: #2c3e50;
  line-height: 1.7;
}
.empty-state { text-align: center; color: #909497; padding: 14px; }
</style>
