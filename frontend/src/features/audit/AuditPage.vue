<template>
  <AppShell>
    <div class="flex flex-1 flex-col gap-5 px-6 pt-6 pb-4 animate-slide-up">
      <div>
        <h1 class="text-[22px] font-bold text-[var(--gov-text)]">审计日志</h1>
        <p class="mt-1 text-[13px] text-[var(--gov-text-muted)]">查看系统操作日志与变更记录。</p>
      </div>

      <DataTable
        :columns="columns"
        :rows="filteredRows"
        :total="filteredRows.length"
        :page="page"
        :page-size="pageSize"
        :loading="loading"
        row-key="id"
        @page-change="onPageChange"
      >
        <template #filters>
          <div class="flex flex-wrap gap-3 items-center">
            <select v-model="filters.operator" @change="onFilterChange" class="gov-select text-sm">
              <option value="">全部操作人</option>
              <option v-for="u in operatorOptions" :key="u" :value="u">{{ u }}</option>
            </select>
            <select v-model="filters.action" @change="onFilterChange" class="gov-select text-sm">
              <option value="">全部操作类型</option>
              <option v-for="a in actionOptions" :key="a.value" :value="a.value">{{ a.label }}</option>
            </select>
            <select v-model="filters.timeRange" @change="onFilterChange" class="gov-select text-sm">
              <option value="">全部时间</option>
              <option value="today">今天</option>
              <option value="3d">最近 3 天</option>
              <option value="7d">最近 7 天</option>
              <option value="30d">最近 30 天</option>
            </select>
            <input v-model.trim="filters.keyword" @keyup.enter="onFilterChange" placeholder="搜索任务ID / 批次ID / 备注..." class="gov-filter-input text-sm w-[240px]" />
            <button @click="onFilterChange" class="gov-btn text-sm">查询</button>
            <button @click="reset" class="text-sm text-[var(--gov-text-muted)] hover:text-[var(--gov-text)] transition">重置</button>
          </div>
        </template>

        <template #cell-action="{ value }">
          <span class="text-xs rounded-lg px-2 py-0.5 border font-medium whitespace-nowrap" :class="actionClass(value)">{{ actionLabel(value) }}</span>
        </template>

        <template #cell-note="{ value }">
          <span class="text-xs text-[var(--gov-text-muted)]">{{ localizeNote(value) }}</span>
        </template>

        <template #cell-occurred_at="{ value }">
          <span class="text-sm text-[var(--gov-text-muted)]">{{ fmt(value) }}</span>
        </template>

        <template #actions="{ row }">
          <button @click="viewDetail(row)" class="text-xs text-[var(--gov-primary)] hover:underline">详情</button>
        </template>
      </DataTable>

      <div v-if="error" class="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
        {{ error }}
      </div>
    </div>

    <!-- 详情抽屉 -->
    <DetailDrawer v-model="showDrawer" title="审计详情">
      <div v-if="drawerRow" class="space-y-4">
        <div class="grid grid-cols-2 gap-3 text-sm">
          <div>
            <p class="text-xs text-[var(--gov-text-muted)]">ID</p>
            <p class="mt-0.5 font-mono text-[var(--gov-text)]">{{ drawerRow.id }}</p>
          </div>
          <div>
            <p class="text-xs text-[var(--gov-text-muted)]">操作类型</p>
            <span class="text-xs rounded-lg px-2 py-0.5 border font-medium" :class="actionClass(drawerRow.action)">{{ actionLabel(drawerRow.action) }}</span>
          </div>
          <div>
            <p class="text-xs text-[var(--gov-text-muted)]">任务ID</p>
            <p class="mt-0.5 font-mono text-[var(--gov-text)]">{{ drawerRow.review_task_id || '-' }}</p>
          </div>
          <div>
            <p class="text-xs text-[var(--gov-text-muted)]">批次ID</p>
            <p class="mt-0.5 font-mono text-[var(--gov-text)]">{{ drawerRow.batch_id || '-' }}</p>
          </div>
          <div>
            <p class="text-xs text-[var(--gov-text-muted)]">操作人</p>
            <p class="mt-0.5 text-[var(--gov-text)]">{{ drawerRow.operator_display || drawerRow.operator_name || '-' }}</p>
          </div>
          <div>
            <p class="text-xs text-[var(--gov-text-muted)]">操作时间</p>
            <p class="mt-0.5 text-[var(--gov-text)]">{{ fmt(drawerRow.occurred_at) }}</p>
          </div>
          <div class="col-span-2">
            <p class="text-xs text-[var(--gov-text-muted)]">备注</p>
            <p class="mt-0.5 text-sm text-[var(--gov-text)]">{{ localizeNote(drawerRow.note) || '-' }}</p>
          </div>
        </div>

        <!-- 变更详情 -->
        <div v-if="drawerRow.detail && Object.keys(drawerRow.detail).length" class="space-y-2">
          <p class="text-xs font-semibold text-[var(--gov-text-muted)]">操作详情</p>
          <pre class="rounded-lg border border-[var(--gov-border)] bg-slate-50/50 p-2 text-xs whitespace-pre-wrap break-words leading-5">{{ formatSnapshot(drawerRow.detail) }}</pre>
        </div>

        <!-- 变更前后快照 -->
        <div v-if="drawerRow.before_snapshot || drawerRow.after_snapshot" class="space-y-3">
          <div v-if="drawerRow.before_snapshot">
            <p class="text-xs font-semibold text-[var(--gov-text-muted)] mb-1">变更前</p>
            <pre class="rounded-lg border border-[var(--gov-border)] bg-red-50/50 p-2 text-xs whitespace-pre-wrap break-words leading-5">{{ formatSnapshot(drawerRow.before_snapshot) }}</pre>
          </div>
          <div v-if="drawerRow.after_snapshot">
            <p class="text-xs font-semibold text-[var(--gov-text-muted)] mb-1">变更后</p>
            <pre class="rounded-lg border border-[var(--gov-border)] bg-green-50/50 p-2 text-xs whitespace-pre-wrap break-words leading-5">{{ formatSnapshot(drawerRow.after_snapshot) }}</pre>
          </div>
        </div>
      </div>
    </DetailDrawer>
  </AppShell>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { formatDateTime } from '@/utils/datetime'

import AppShell from '@/layouts/AppShell.vue'
import DataTable from '@/shared/components/DataTable.vue'
import DetailDrawer from '@/shared/components/DetailDrawer.vue'
import { listAuditLogs } from '@/api/archive'
import { listUsers } from '@/api/admin'

const allRows = ref([])
const userMap = ref({})
const page = ref(1)
const pageSize = ref(20)
const loading = ref(false)
const error = ref('')

const filters = ref({ action: '', keyword: '', operator: '', timeRange: '' })
const showDrawer = ref(false)
const drawerRow = ref(null)

const columns = [
  { key: 'id', label: 'ID', width: '60px', mono: true },
  { key: 'operator_display', label: '操作人', width: '100px' },
  { key: 'action', label: '操作类型', width: '120px' },
  { key: 'review_task_id', label: '任务ID', width: '120px', mono: true },
  { key: 'batch_id', label: '批次ID', width: '120px', mono: true },
  { key: 'note', label: '备注', muted: true },
  { key: 'occurred_at', label: '操作时间', width: '170px' },
]

// ── 操作类型：完整中文映射 ──
const actionLabels = {
  set_role: '修改角色',
  update_display_name: '修改显示名',
  update_quota: '修改配额',
  reset_quota: '重置配额',
  import_files: '导入文件',
  claim: '任务认领',
  submit: '提交处理',
  release_decision: '放行决策',
  rework_request: '返工申请',
  rework_accept: '返工受理',
  rework_reject: '返工驳回',
  create_tenant: '新建租户',
  update_tenant: '更新租户',
  assign_user_to_tenant: '分配用户到租户',
  workflow_start: '启动工作流',
  approve_user: '审批通过',
  reject_user: '审批驳回',
}

const actionOptions = computed(() => {
  const seen = new Set()
  for (const row of allRows.value) {
    if (row.action) seen.add(row.action)
  }
  return Array.from(seen)
    .sort()
    .map((v) => ({ value: v, label: actionLabel(v) }))
})

const operatorOptions = computed(() => {
  const names = new Set()
  for (const row of allRows.value) {
    if (row.operator_display) names.add(row.operator_display)
  }
  return Array.from(names).sort()
})

// ── 前端过滤（包含操作人、动作类型、时间、关键词） ──
const filteredRows = computed(() => {
  let list = allRows.value
  if (filters.value.operator) {
    list = list.filter((r) => r.operator_display === filters.value.operator)
  }
  if (filters.value.action) {
    list = list.filter((r) => r.action === filters.value.action)
  }
  if (filters.value.timeRange) {
    const now = Date.now()
    const msMap = { today: 86400000, '3d': 3 * 86400000, '7d': 7 * 86400000, '30d': 30 * 86400000 }
    const ms = msMap[filters.value.timeRange] || 0
    if (ms) {
      const cutoff = now - ms
      list = list.filter((r) => {
        const ts = r.occurred_at ? new Date(r.occurred_at).getTime() : 0
        return ts >= cutoff
      })
    }
  }
  if (filters.value.keyword) {
    const q = filters.value.keyword.toLowerCase()
    list = list.filter((r) => {
      const haystack = [r.review_task_id, r.batch_id, r.operator_name, r.note, r.action]
        .filter(Boolean)
        .join(' ')
        .toLowerCase()
      return haystack.includes(q)
    })
  }
  return list
})

function fmt(v) {
  return formatDateTime(v)
}

function actionLabel(v) {
  return actionLabels[v] || v || '-'
}

function actionClass(action) {
  const a = String(action || '').toLowerCase()
  if (a === 'submit' || a === 'release_decision' || a === 'approve_user') return 'border-green-300 text-green-700 bg-green-50'
  if (a === 'rework_request' || a === 'rework_reject' || a === 'reject_user') return 'border-red-300 text-red-600 bg-red-50'
  if (a === 'rework_accept') return 'border-amber-300 text-amber-700 bg-amber-50'
  if (a === 'claim' || a === 'workflow_start' || a === 'import_files') return 'border-blue-300 text-blue-600 bg-blue-50'
  if (a === 'create_tenant' || a === 'update_tenant' || a === 'assign_user_to_tenant') return 'border-purple-300 text-purple-600 bg-purple-50'
  if (a === 'set_role' || a === 'update_display_name' || a === 'update_quota' || a === 'reset_quota') return 'border-indigo-300 text-indigo-600 bg-indigo-50'
  return 'border-slate-300 text-slate-600 bg-slate-50'
}

const noteLabels = {
  '任务已分配': '任务已分配',
  '任务已提交处理': '任务已提交处理',
  '返工任务已创建': '返工任务已创建',
  '返工任务已受理': '返工任务已受理',
  '返工任务已驳回': '返工任务已驳回',
  '已创建返工任务': '已创建返工任务',
  '已完成放行决策': '已完成放行决策',
}
function localizeNote(v) {
  if (!v) return '-'
  return noteLabels[v] || v
}

function formatSnapshot(snapshot) {
  if (!snapshot) return ''
  if (typeof snapshot === 'string') return snapshot
  return JSON.stringify(snapshot, null, 2)
}

function viewDetail(row) {
  drawerRow.value = row
  showDrawer.value = true
}

async function loadUserMap() {
  try {
    const res = await listUsers({ page: 1, page_size: 500 })
    const users = res.data?.items || (Array.isArray(res.data) ? res.data : [])
    const map = {}
    for (const u of users) {
      const uname = String(u.username || '').trim()
      const display = u.display_name || uname
      if (uname) map[uname] = display
      if (u.id != null) map[String(u.id)] = display
    }
    userMap.value = map
  } catch (e) {
    console.warn('加载用户列表失败，操作人将显示原始用户名', e)
  }
}

function resolveOperatorName(raw) {
  if (!raw) return '-'
  return userMap.value[raw] || raw
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    await loadUserMap()
    const res = await listAuditLogs({
      page: 1,
      page_size: 2000,
    })
    const data = res.data || {}
    allRows.value = (data.items || [])
      .map((item) => ({
        ...item,
        operator_display: resolveOperatorName(item.operator_name),
      }))
      .sort((a, b) => {
        const ta = a.occurred_at ? new Date(a.occurred_at).getTime() : 0
        const tb = b.occurred_at ? new Date(b.occurred_at).getTime() : 0
        return tb - ta
      })
  } catch (e) {
    console.error('加载审计日志失败', e)
    error.value = '加载审计日志失败，请稍后重试。'
    allRows.value = []
  } finally {
    loading.value = false
  }
}

function onFilterChange() {
  page.value = 1
}

function reset() {
  filters.value = { action: '', keyword: '', operator: '', timeRange: '' }
  page.value = 1
}

function onPageChange(p) {
  page.value = p
}

onMounted(load)
</script>
