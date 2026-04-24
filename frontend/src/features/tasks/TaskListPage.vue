<template>
  <AppShell>
    <div class="flex flex-1 flex-col gap-5 px-6 pt-6 pb-4 animate-slide-up">
      <div class="flex items-center justify-between gap-3">
        <div>
          <h1 class="text-[22px] font-bold text-[var(--gov-text)]">任务列表</h1>
          <p class="mt-1 text-[13px] text-[var(--gov-text-muted)]">查看和处理您的审核任务。</p>
        </div>
        <div class="flex items-center gap-2">
          <span v-if="refreshStatusText" class="hidden text-xs text-[var(--gov-text-muted)] md:inline">{{ refreshStatusText }}</span>
          <button @click="handleManualRefresh" class="inline-flex items-center gap-1.5 rounded-lg border border-[var(--gov-border)] bg-white px-3 py-1.5 text-xs font-medium text-[var(--gov-text-muted)] transition hover:bg-slate-50 hover:border-[var(--gov-border-strong)]">
            <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M16.023 9.348h4.992v-.001M2.985 19.644v-4.992m0 0h4.992m-4.993 0l3.181 3.183a8.25 8.25 0 0013.803-3.7M4.031 9.865a8.25 8.25 0 0113.803-3.7l3.181 3.182m0-4.991v4.99"/>
            </svg>
            刷新
          </button>
        </div>
      </div>

      <DataTable
        :columns="columns"
        :rows="tasks"
        :total="total"
        :page="page"
        :page-size="pageSize"
        :loading="loading"
        row-key="id"
        clickable
        :selectable="canAssignTask"
        :row-selectable="isRowSelectable"
        :selected-keys="selectedIds"
        @row-click="handleRowClick"
        @page-change="handlePageChange"
        @selection-change="onSelectionChange"
      >
        <template #filters>
          <div class="flex gap-3 flex-wrap items-center">
            <select v-model="filters.type" @change="reloadFromFirstPage" class="gov-select text-sm">
              <option value="">全部类型</option>
              <option value="boundary_review">边界校正</option>
              <option value="metadata_review">元数据检录</option>
              <option value="order_review">排序复核</option>
              <option value="final_release">发布确认</option>
              <option value="rework">返工处理</option>
            </select>
            <select v-model="filters.status" @change="reloadFromFirstPage" class="gov-select text-sm">
              <option value="">全部状态</option>
              <option value="pending">待处理</option>
              <option value="processing">处理中</option>
              <option value="human_review">待人工审核</option>
              <option value="done">已完成</option>
              <option value="failed">失败</option>
            </select>
            <select v-model="filters.creator" @change="reloadFromFirstPage" class="gov-select text-sm">
              <option value="">全部创建人</option>
              <option v-for="name in creatorOptions" :key="name" :value="name">{{ name }}</option>
            </select>
            <select v-model="filters.assignee" @change="reloadFromFirstPage" class="gov-select text-sm">
              <option value="">全部执行人</option>
              <option v-for="name in assigneeOptions" :key="name" :value="name">{{ name }}</option>
            </select>
            <input
              v-model.trim="filters.keyword"
              @keyup.enter="reloadFromFirstPage"
              class="gov-filter-input text-sm w-[220px]"
              placeholder="批次ID / 任务ID"
            />
            <button @click="reloadFromFirstPage" class="gov-btn text-sm">查询</button>
            <button @click="resetFilters" class="px-2 text-sm text-[var(--gov-text-muted)] hover:text-[var(--gov-text)]">重置</button>
          </div>
        </template>

        <template #cell-type="{ value }">
          <span class="inline-flex items-center rounded-lg px-2 py-0.5 text-xs font-medium text-[var(--gov-text-muted)] bg-slate-100 border border-slate-200/60">
            {{ formatTaskType(value) }}
          </span>
        </template>

        <template #cell-status="{ value }">
          <StatusBadge :status="value" />
        </template>

        <template #cell-assignee="{ row }">
          <span class="text-sm">{{ row.assignee_name || row.assignee || '-' }}</span>
        </template>

        <template #cell-origin="{ row }">
          <span v-if="isMyImport(row)" class="inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium bg-blue-50 text-blue-600 border border-blue-200">我导入</span>
          <span v-else class="inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium bg-amber-50 text-amber-600 border border-amber-200">被分配</span>
        </template>

        <template #cell-created_by_name="{ row }">
          <span class="text-sm">{{ row.created_by_name || row.created_by || '-' }}</span>
        </template>

        <template #cell-created_at="{ value }">
          <span class="text-sm text-[var(--gov-text-muted)]">{{ formatDate(value) }}</span>
        </template>

        <template #actions="{ row }">
          <div class="flex gap-2 justify-end">
            <button v-if="canHandleTask(row)" @click.stop="goToTask(row)" class="text-xs text-[var(--gov-primary)] hover:underline">处理</button>
            <button v-if="canAssignRow(row)" @click.stop="openAssign(row)" class="text-xs text-amber-600 hover:underline">分配</button>
          </div>
        </template>
      </DataTable>

      <div v-if="loadError" class="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
        {{ loadError }}
      </div>

      <div v-if="opMsg" class="rounded-lg border p-3 text-sm" :class="opMsg.ok ? 'border-green-200 bg-green-50 text-green-700' : 'border-red-200 bg-red-50 text-red-700'">
        {{ opMsg.text }}
      </div>

      <!-- 批量分配悬浮栏 -->
      <Transition name="slide-up">
        <div v-if="selectedIds.size > 0" class="sticky bottom-4 z-20 mx-auto w-fit rounded-xl border border-blue-200 bg-white/95 backdrop-blur px-5 py-3 shadow-lg flex items-center gap-4">
          <span class="text-sm text-[var(--gov-text)]">已选 <span class="font-bold text-[var(--gov-primary)]">{{ selectedIds.size }}</span> 项</span>
          <button @click="openBatchAssign" class="gov-btn text-sm">批量分配</button>
          <button @click="selectedIds = new Set()" class="text-xs text-[var(--gov-text-muted)] hover:text-[var(--gov-text)]">清空</button>
        </div>
      </Transition>
    </div>

    <div v-if="showAssign" class="gov-modal-backdrop">
      <div class="gov-modal-panel w-[420px] p-5 rounded-lg">
        <h3 class="text-base font-semibold text-[var(--gov-text)]">{{ batchAssignMode ? '批量分配' : '任务分配' }}</h3>
        <p class="text-sm text-[var(--gov-text-muted)] mt-1">
          {{ batchAssignMode ? `已选 ${batchAssignTaskIds.length} 个任务` : `任务 ${selectedTask?.id} / ${formatTaskType(selectedTask?.type)}` }}
        </p>

        <div class="mt-4 space-y-3">
          <div>
            <label class="text-sm text-[var(--gov-text-muted)] block mb-1">选择执行人</label>
            <select v-model="assignForm.userId" class="w-full gov-select text-sm">
              <option value="">请选择</option>
              <option v-for="u in assignableUsers" :key="u.id || u.user_id || u.username" :value="u.id || u.user_id || u.username">
                {{ u.display_name || u.username }}
              </option>
            </select>
          </div>
          <div>
            <label class="text-sm text-[var(--gov-text-muted)] block mb-1">备注</label>
            <textarea v-model="assignForm.notes" rows="2" class="w-full gov-filter-input text-sm resize-none" placeholder="可选"></textarea>
          </div>
        </div>

        <div class="mt-5 flex justify-end gap-2">
          <button @click="closeAssign" class="px-4 py-2 border border-[var(--gov-border)] text-sm rounded-lg text-[var(--gov-text-muted)] hover:bg-slate-50 transition-all">取消</button>
          <button @click="submitAssign" :disabled="assigning || !assignForm.userId" class="gov-btn text-sm disabled:opacity-50">
            {{ assigning ? '提交中...' : '确认分配' }}
          </button>
        </div>
      </div>
    </div>
  </AppShell>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { formatDateTime } from '@/utils/datetime'

import AppShell from '@/layouts/AppShell.vue'
import DataTable from '@/shared/components/DataTable.vue'
import StatusBadge from '@/shared/components/StatusBadge.vue'
import { useAuthState } from '@/composables/useAuthState'
import { listReviewTasks, getMyAssignedTasks, assignTask } from '@/api/archive'
import { listUsers } from '@/api/admin'
import { buildAuthProfile } from '@/utils/authz.js'
import { formatRefreshTime } from '@/features/batches/progress'

const route = useRoute()
const router = useRouter()
const { authProfile, auth } = useAuthState()

function isMyImport(task) {
  const myName = auth.value.display_name || auth.value.username
  const creator = task?.created_by_name || task?.created_by
  if (!myName || !creator) return false
  return myName === creator
}

const canAssignTask = computed(() => authProfile.value.isTenantAdmin)
const canViewAll = computed(() => authProfile.value.isTenantAdmin)
const isOperatorUser = computed(() => !authProfile.value.isSysAdmin && !authProfile.value.isTenantAdmin && authProfile.value.hasOperator)

const tasks = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const loading = ref(false)

const loadError = ref('')
const opMsg = ref(null)
const filters = ref({ type: '', status: '', keyword: '', creator: '', assignee: '' })
const allTasksCache = ref([])

const columns = [
  { key: 'id', label: '任务ID', width: '140px', mono: true },
  { key: 'type', label: '任务类型', width: '130px' },
  { key: 'batch_id', label: '批次ID', width: '180px' },
  { key: 'origin', label: '来源', width: '80px' },
  { key: 'assignee', label: '执行人', width: '100px' },
  { key: 'created_by_name', label: '创建人', width: '100px' },
  { key: 'status', label: '状态', width: '120px' },
  { key: 'created_at', label: '创建时间', width: '160px' },
]

const showAssign = ref(false)
const assigning = ref(false)
const selectedTask = ref(null)
const assignableUsers = ref([])
const assignForm = ref({ userId: '', notes: '' })
const lastRefreshedAt = ref(null)
const selectedIds = ref(new Set())
const batchAssignMode = ref(false)
const batchAssignTaskIds = ref([])

const AUTO_REFRESH_MS = 15000
const ACTIVE_TASK_STATUSES = new Set(['pending', 'processing', 'human_review', 'claimed', 'running'])
let taskAutoRefreshTimer = null
let taskLoadInFlight = false

const shouldPollForTasks = computed(() => {
  const selectedStatus = String(filters.value.status || '').trim().toLowerCase()
  if (!selectedStatus || ACTIVE_TASK_STATUSES.has(selectedStatus)) {
    return true
  }
  return tasks.value.some((task) => ACTIVE_TASK_STATUSES.has(String(task?.status || '').trim().toLowerCase()))
})

const refreshStatusText = computed(() => {
  const stamp = formatRefreshTime(lastRefreshedAt.value)
  if (shouldPollForTasks.value) {
    return stamp ? `${stamp} 更新 · 任务列表每15s自动刷新` : '任务列表每15s自动刷新'
  }
  return stamp ? `${stamp} 更新` : ''
})

function normalizeTaskType(type) {
  return {
    boundary: 'boundary_review',
    boundary_review: 'boundary_review',
    metadata: 'metadata_review',
    metadata_review: 'metadata_review',
    ordering: 'order_review',
    order_review: 'order_review',
    final_release: 'final_release',
    rework: 'rework',
  }[String(type || '').trim()] || String(type || '').trim()
}

function buildParams() {
  return {
    page: page.value,
    page_size: pageSize.value,
    type: filters.value.type || undefined,
    status: filters.value.status || undefined,
    q: filters.value.keyword || undefined,
  }
}

function matchesTaskKeyword(task, keyword) {
  const q = String(keyword || '').trim().toLowerCase()
  if (!q) return true
  const haystack = [
    task?.id,
    task?.review_task_id,
    task?.batch_id,
    task?.title,
    task?.reason,
    task?.assignee,
    task?.assignee_name,
  ]
    .filter(Boolean)
    .join(' ')
    .toLowerCase()
  return haystack.includes(q)
}

function filterAssignedTasks(items, params) {
  const normalizedType = normalizeTaskType(params.type)
  return items.filter((task) => {
    const taskType = normalizeTaskType(task?.type || task?.task_type)
    if (normalizedType && taskType !== normalizedType) return false
    return matchesTaskKeyword(task, params.q)
  })
}

function extractArray(data, keys = ['items', 'tasks']) {
  for (const key of keys) {
    if (Array.isArray(data?.[key])) return data[key]
  }
  if (Array.isArray(data)) return data
  return []
}

function syncSelectedTask(nextTasks) {
  if (!selectedTask.value?.id) return
  const nextSelected = nextTasks.find((task) => String(task.id) === String(selectedTask.value.id))
  if (nextSelected) {
    selectedTask.value = nextSelected
  }
}

function applyLocalFilters(items) {
  let result = items
  const cf = filters.value.creator
  if (cf) {
    result = result.filter(t => (t.created_by_name || t.created_by) === cf)
  }
  const af = filters.value.assignee
  if (af) {
    result = result.filter(t => (t.assignee_name || t.assignee) === af)
  }
  return result
}

async function loadTasks(options = {}) {
  if (taskLoadInFlight) return
  taskLoadInFlight = true
  if (!options.silent) {
    loading.value = true
  }
  loadError.value = ''
  try {
    const params = buildParams()
    // When local filters are active, fetch all from server so client-side filtering works
    const serverParams = (filters.value.creator || filters.value.assignee)
      ? { ...params, page: 1, page_size: 500 }
      : params
    const res = canViewAll.value
      ? await listReviewTasks(serverParams)
      : await getMyAssignedTasks({
          page: 1,
          page_size: 500,
          status: params.status,
        })
    const data = res.data || {}
    const items = data.items || data.tasks || []

    // Cache all items (before local filters) for dropdown options
    if (!options.silent) {
      allTasksCache.value = items
    }

    if (canViewAll.value) {
      const filtered = applyLocalFilters(items)
      total.value = filtered.length
      const start = (page.value - 1) * pageSize.value
      tasks.value = filtered.slice(start, start + pageSize.value)
    } else {
      const filteredItems = applyLocalFilters(filterAssignedTasks(items, params))
      total.value = filteredItems.length
      const start = (page.value - 1) * pageSize.value
      tasks.value = filteredItems.slice(start, start + pageSize.value)
    }
    syncSelectedTask(tasks.value)
    lastRefreshedAt.value = new Date()
  } catch (error) {
    console.error('加载任务失败', error)
    loadError.value = '加载任务失败，请检查网络或稍后重试。'
    tasks.value = []
    total.value = 0
  } finally {
    if (!options.silent) {
      loading.value = false
    }
    taskLoadInFlight = false
  }
}

function startAutoRefresh() {
  stopAutoRefresh()
  if (!shouldPollForTasks.value) return
  taskAutoRefreshTimer = window.setInterval(() => {
    if (!document.hidden && !showAssign.value && !assigning.value) {
      loadTasks({ silent: true })
    }
  }, AUTO_REFRESH_MS)
}

function stopAutoRefresh() {
  if (taskAutoRefreshTimer) {
    window.clearInterval(taskAutoRefreshTimer)
    taskAutoRefreshTimer = null
  }
}

async function loadAssignableUsers() {
  if (!canAssignTask.value) return
  try {
    const res = await listUsers({ page: 1, page_size: 200 })
    const items = extractArray(res.data, ['items'])
    assignableUsers.value = items.filter((u) => {
      const profile = buildAuthProfile(u)
      return !profile.isSysAdmin && !profile.isTenantAdmin && profile.hasOperator
    })
  } catch (error) {
    console.error('加载用户失败', error)
  }
}

function reloadFromFirstPage() {
  page.value = 1
  loadTasks()
}

function resetFilters() {
  filters.value = { type: '', status: '', keyword: '', creator: '', assignee: '' }
  reloadFromFirstPage()
}

const creatorOptions = computed(() => {
  const names = new Set()
  for (const t of allTasksCache.value) {
    const n = t.created_by_name || t.created_by
    if (n) names.add(n)
  }
  return [...names].sort()
})

const assigneeOptions = computed(() => {
  const names = new Set()
  for (const t of allTasksCache.value) {
    const n = t.assignee_name || t.assignee
    if (n) names.add(n)
  }
  return [...names].sort()
})

async function handleManualRefresh() {
  await loadTasks()
}

function handlePageChange(p) {
  page.value = p
  loadTasks()
}

function formatTaskType(type) {
  const map = {
    boundary: '边界校正',
    boundary_review: '边界校正',
    metadata: '元数据检录',
    metadata_review: '元数据检录',
    ordering: '排序复核',
    order_review: '排序复核',
    final_release: '发布确认',
    rework: '返工处理',
  }
  return map[type] || type || '-'
}

function formatDate(value) {
  return formatDateTime(value)
}

function resolveTaskRoute(task) {
  const taskType = normalizeTaskType(task?.type || task?.task_type)
  if (taskType === 'boundary_review') return `/review/structure/${task.id}`
  if (taskType === 'metadata_review') return `/review/catalog/${task.id}`
  if (taskType === 'final_release') return authProfile.value.isTenantAdmin ? `/release/console/${task.id}` : null
  if (taskType === 'rework') return '/rework'
  return `/review/${task.id}`
}

function goToTask(task) {
  if (!task) return
  const target = resolveTaskRoute(task)
  if (!target) return
  router.push(target)
}

function handleRowClick(task) {
  if (canHandleTask(task)) {
    goToTask(task)
  }
}

const DONE_STATUSES = ['completed', 'done', 'approved', 'rejected', 'released']

function isRowSelectable(task) {
  if (!task) return false
  const taskStatus = String(task?.status || '').toLowerCase()
  return !DONE_STATUSES.includes(taskStatus)
}

function canAssignRow(task) {
  if (!canAssignTask.value || !task) return false
  if (!isRowSelectable(task)) return false
  return normalizeTaskType(task?.type || task?.task_type) !== 'final_release'
}

function canHandleTask(task) {
  if (!task) return false
  const taskType = normalizeTaskType(task?.type || task?.task_type)
  if (taskType === 'final_release') {
    return authProfile.value.isTenantAdmin
  }
  return authProfile.value.isTenantAdmin || isOperatorUser.value
}

function onSelectionChange(next) {
  selectedIds.value = next
}

function openAssign(task) {
  batchAssignMode.value = false
  batchAssignTaskIds.value = []
  selectedTask.value = task
  assignForm.value = { userId: '', notes: '' }
  showAssign.value = true
}

function openBatchAssign() {
  const ids = [...selectedIds.value]
  if (!ids.length) return
  batchAssignMode.value = true
  batchAssignTaskIds.value = ids
  selectedTask.value = null
  assignForm.value = { userId: '', notes: '' }
  showAssign.value = true
}

function closeAssign() {
  showAssign.value = false
  selectedTask.value = null
  batchAssignMode.value = false
  batchAssignTaskIds.value = []
}

async function submitAssign() {
  if (!assignForm.value.userId) return
  const isBatch = batchAssignMode.value
  const taskIds = isBatch ? batchAssignTaskIds.value : (selectedTask.value ? [selectedTask.value.id] : [])
  if (!taskIds.length) return
  assigning.value = true
  opMsg.value = null
  try {
    const assignee = assignableUsers.value.find((user) => String(user.id || user.user_id || user.username) === String(assignForm.value.userId))
    await assignTask({
      task_ids: taskIds,
      assignee_id: assignee?.id || assignee?.user_id || Number(assignForm.value.userId) || undefined,
      assignee_username: assignee?.username || undefined,
      notes: assignForm.value.notes || undefined,
    })
    opMsg.value = { ok: true, text: isBatch ? `${taskIds.length} 个任务已批量分配` : `任务 ${taskIds[0]} 已分配` }
    closeAssign()
    if (isBatch) selectedIds.value = new Set()
    await loadTasks()
  } catch (error) {
    console.error('任务分配失败', error)
    opMsg.value = { ok: false, text: '任务分配失败：' + (error?.response?.data?.detail || error.message || '未知错误') }
  } finally {
    assigning.value = false
  }
}

function applyRouteFilters() {
  filters.value = {
    ...filters.value,
    type: route.query.type ? String(route.query.type) : '',
    keyword: route.query.batchId
      ? String(route.query.batchId)
      : route.query.keyword
        ? String(route.query.keyword)
        : filters.value.keyword,
  }
}

onMounted(async () => {
  applyRouteFilters()
  await Promise.all([loadTasks(), loadAssignableUsers()])
})

watch(shouldPollForTasks, (active) => {
  if (active) {
    startAutoRefresh()
  } else {
    stopAutoRefresh()
  }
})

watch(() => [route.query.type, route.query.batchId, route.query.keyword], () => {
  applyRouteFilters()
  reloadFromFirstPage()
})

onBeforeUnmount(() => {
  stopAutoRefresh()
})
</script>
