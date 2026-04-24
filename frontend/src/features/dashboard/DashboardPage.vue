<template>
  <AppShell>
    <div class="flex flex-1 flex-col gap-6 px-6 pt-6 pb-4 dash-animate">
      <!-- Error banner -->
      <div v-if="loadError" class="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-gradient-to-r from-amber-50 to-orange-50/60 px-4 py-3 shadow-sm">
        <svg class="mt-0.5 h-4 w-4 flex-shrink-0 text-amber-500" fill="currentColor" viewBox="0 0 20 20">
          <path fill-rule="evenodd" d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z" clip-rule="evenodd"/>
        </svg>
        <span class="text-xs text-amber-700">{{ loadError }}</span>
      </div>

      <!-- Page header -->
      <div class="flex items-end justify-between">
        <div>
          <h1 class="text-[20px] font-semibold text-[var(--gov-text)]">
            {{ greeting }}，{{ displayName }}
          </h1>
          <p class="mt-1 text-[13px] text-[var(--gov-text-muted)]">
            {{ todayStr }} · 实时监控数据生产任务与资产流转状态
          </p>
        </div>
        <button
          @click="handleManualRefresh"
          :disabled="refreshing"
          class="flex items-center gap-1.5 rounded-lg border border-[var(--gov-border)] bg-white px-3 py-1.5 text-[12px] font-medium text-[var(--gov-text-muted)] shadow-sm transition-all hover:bg-slate-50 hover:border-[var(--gov-border-strong)] hover:text-[var(--gov-text)] disabled:opacity-50"
        >
          <svg class="h-3.5 w-3.5" :class="{ 'animate-spin': refreshing }" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M16.023 9.348h4.992v-.001M2.985 19.644v-4.992m0 0h4.992m-4.993 0l3.181 3.183a8.25 8.25 0 0013.803-3.7M4.031 9.865a8.25 8.25 0 0113.803-3.7l3.181 3.182M2.985 19.644l3.181-3.182"/></svg>
          {{ refreshing ? '刷新中...' : '刷新' }}
        </button>
      </div>

      <!-- KPI stat cards -->
      <div class="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <StatCard
          v-for="card in kpiCards"
          :key="card.label"
          :label="card.label"
          :value="card.value"
          :sub="card.sub"
          :color="card.color"
          :loading="statsLoading"
        />
      </div>

      <!-- Two-column widget area -->
      <div class="grid flex-1 gap-5 lg:grid-cols-5" style="min-height: 0">
        <!-- 我的待办 widget (60%) -->
        <div class="flex flex-col overflow-hidden rounded-xl border border-[var(--gov-border)] bg-white shadow-sm lg:col-span-3">
          <div class="flex items-center justify-between border-b border-[var(--gov-border)] px-5 py-3.5">
            <div class="flex items-center gap-2">
              <div class="flex h-7 w-7 items-center justify-center rounded-lg bg-amber-50">
                <svg class="h-4 w-4 text-amber-500" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M8.25 6.75h12M8.25 12h12m-12 5.25h12M3.75 6.75h.007v.008H3.75V6.75zm.375 0a.375.375 0 11-.75 0 .375.375 0 01.75 0zM3.75 12h.007v.008H3.75V12zm.375 0a.375.375 0 11-.75 0 .375.375 0 01.75 0zm-.375 5.25h.007v.008H3.75v-.008zm.375 0a.375.375 0 11-.75 0 .375.375 0 01.75 0z"/></svg>
              </div>
              <h3 class="text-[15px] font-bold text-[var(--gov-text)]">我的待办</h3>
              <span v-if="pendingTasks.length" class="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-600">{{ pendingTasks.length }}</span>
            </div>
            <button class="rounded-md px-2.5 py-1 text-[12px] font-medium text-[var(--gov-primary)] transition-colors hover:bg-blue-50" @click="$router.push(todoRoute)">查看全部</button>
          </div>
          <div class="flex-1 overflow-y-auto">
            <div v-if="tasksLoading" class="space-y-0 px-4">
              <div v-for="i in 4" :key="i" class="flex items-center gap-3 border-t border-[var(--gov-border)] py-3">
                <div class="h-2 w-2 animate-pulse rounded-full bg-slate-200"></div>
                <div class="flex-1 space-y-1.5">
                  <div class="h-3.5 w-3/4 animate-pulse rounded bg-slate-100"></div>
                  <div class="h-2.5 w-1/3 animate-pulse rounded bg-slate-100"></div>
                </div>
                <div class="h-5 w-14 animate-pulse rounded-full bg-slate-100"></div>
              </div>
            </div>
            <div v-else-if="!pendingTasks.length" class="flex flex-col items-center justify-center py-10 text-center">
              <div class="mb-2 flex h-12 w-12 items-center justify-center rounded-full bg-slate-50">
                <svg class="h-6 w-6 text-slate-300" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
              </div>
              <p class="text-xs font-medium text-[var(--gov-text-muted)]">暂无待办任务</p>
              <p class="mt-0.5 text-[10px] text-slate-400">所有任务已完成</p>
            </div>
            <div v-else>
              <div
                v-for="task in pendingTasks.slice(0, 6)"
                :key="task.id ?? task.rework_task_id ?? task.record_id"
                class="group flex cursor-pointer items-center gap-3 border-t border-[var(--gov-border)] px-5 py-3.5 transition-all hover:bg-gradient-to-r hover:from-slate-50/80 hover:to-transparent"
                @click="goTask(task)"
              >
                <span class="h-2.5 w-2.5 flex-shrink-0 rounded-full ring-2 ring-white shadow-sm" :class="todoDotClass(task)" />
                <div class="min-w-0 flex-1">
                  <p class="truncate text-[14px] font-semibold text-[var(--gov-text)] group-hover:text-[var(--gov-primary)] transition-colors">{{ localizeTaskTitle(task) }}</p>
                  <p class="mt-0.5 truncate text-[12px] text-[var(--gov-text-muted)] font-mono">{{ task.batch_id || task.record_id || task.id }}</p>
                </div>
                <span class="flex-shrink-0 text-[11px] text-[var(--gov-text-muted)]">{{ formatTime(task.created_at) }}</span>
                <StatusBadge :status="task.type || task.status" />
              </div>
            </div>
          </div>
        </div>

        <!-- 最近批次 widget (40%) -->
        <div class="flex flex-col overflow-hidden rounded-xl border border-[var(--gov-border)] bg-white shadow-sm lg:col-span-2">
          <div class="flex items-center justify-between border-b border-[var(--gov-border)] px-5 py-3.5">
            <div class="flex items-center gap-2">
              <div class="flex h-7 w-7 items-center justify-center rounded-lg bg-blue-50">
                <svg class="h-4 w-4 text-blue-500" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M2.25 12.75V12A2.25 2.25 0 014.5 9.75h15A2.25 2.25 0 0121.75 12v.75m-8.69-6.44l-2.12-2.12a1.5 1.5 0 00-1.061-.44H4.5A2.25 2.25 0 002.25 6v12a2.25 2.25 0 002.25 2.25h15A2.25 2.25 0 0021.75 18V9a2.25 2.25 0 00-2.25-2.25h-5.379a1.5 1.5 0 01-1.06-.44z"/></svg>
              </div>
              <h3 class="text-[15px] font-bold text-[var(--gov-text)]">{{ isSearcher ? '最近入库卷宗' : '最近批次' }}</h3>
            </div>
            <button class="rounded-md p-1.5 text-[var(--gov-text-muted)] transition-colors hover:bg-slate-100 hover:text-[var(--gov-text)]" @click="$router.push(isSearcher ? '/archives' : '/batches')">
              <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M13.5 6H5.25A2.25 2.25 0 003 8.25v10.5A2.25 2.25 0 005.25 21h10.5A2.25 2.25 0 0018 18.75V10.5m-10.5 6L21 3m0 0h-5.25M21 3v5.25"/></svg>
            </button>
          </div>
          <div class="flex-1 overflow-y-auto">
            <div v-if="recentLoading" class="space-y-0 px-4">
              <div v-for="i in 4" :key="i" class="flex flex-col gap-1.5 border-t border-[var(--gov-border)] py-3">
                <div class="flex items-center justify-between">
                  <div class="h-3.5 w-2/3 animate-pulse rounded bg-slate-100"></div>
                  <div class="h-5 w-14 animate-pulse rounded-full bg-slate-100"></div>
                </div>
                <div class="h-1.5 w-full animate-pulse rounded-full bg-slate-100"></div>
              </div>
            </div>
            <div v-else-if="!recentItems.length" class="flex flex-col items-center justify-center py-10 text-center">
              <div class="mb-2 flex h-12 w-12 items-center justify-center rounded-full bg-slate-50">
                <svg class="h-6 w-6 text-slate-300" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M20.25 7.5l-.625 10.632a2.25 2.25 0 01-2.247 2.118H6.622a2.25 2.25 0 01-2.247-2.118L3.75 7.5M10 11.25h4M3.375 7.5h17.25c.621 0 1.125-.504 1.125-1.125v-1.5c0-.621-.504-1.125-1.125-1.125H3.375c-.621 0-1.125.504-1.125 1.125v1.5c0 .621.504 1.125 1.125 1.125z" />
                </svg>
              </div>
              <p class="text-xs font-medium text-[var(--gov-text-muted)]">暂无记录</p>
              <p class="mt-0.5 text-[10px] text-slate-400">导入批次后将在此显示</p>
            </div>
            <div v-else>
              <div
                v-for="item in recentItems.slice(0, 6)"
                :key="item.batch_id || item.id"
                class="group cursor-pointer border-t border-[var(--gov-border)] px-4 py-3 transition-colors hover:bg-slate-50/70"
                @click="goItem(item)"
              >
                <div class="flex items-center justify-between">
                  <p class="min-w-0 flex-1 truncate text-[14px] font-medium text-[var(--gov-text)] group-hover:text-[var(--gov-primary)] transition-colors">{{ item.filename || item.batch_id || item.title || item.id }}</p>
                  <StatusBadge class="ml-2 flex-shrink-0" :status="item.status" />
                </div>
                <template v-if="!isSearcher">
                  <div class="mt-2.5 flex items-center gap-2.5">
                    <div class="h-2 min-w-[60px] flex-1 overflow-hidden rounded-full bg-slate-100">
                      <div
                        class="h-2 rounded-full transition-all duration-700 ease-out"
                        :class="getRecentBatchProgress(item) >= 100 ? 'bg-gradient-to-r from-emerald-400 to-emerald-500' : 'bg-gradient-to-r from-blue-400 to-blue-600'"
                        :style="{ width: `${getRecentBatchProgress(item)}%` }"
                      ></div>
                    </div>
                    <span class="w-9 text-right text-[10px] font-semibold font-mono" :class="getRecentBatchProgress(item) >= 100 ? 'text-emerald-500' : 'text-blue-500'">{{ getRecentBatchProgress(item) }}%</span>
                  </div>
                </template>
              </div>
            </div>
          </div>
          <!-- New batch button at bottom -->
          <div v-if="canImport" class="border-t border-[var(--gov-border)] px-5 py-3">
            <button
              class="flex w-full items-center justify-center gap-2 rounded-lg border border-dashed border-blue-200 bg-blue-50/50 py-2.5 text-[13px] font-medium text-blue-500 transition-all hover:bg-blue-50 hover:border-blue-300 hover:shadow-sm"
              @click="$router.push('/batches/new')"
            >
              <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
              </svg>
              新建批次
            </button>
          </div>
        </div>
      </div>
    </div>
  </AppShell>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import AppShell from '@/layouts/AppShell.vue'
import StatCard from '@/shared/components/StatCard.vue'
import StatusBadge from '@/shared/components/StatusBadge.vue'
import { useAuthState } from '@/composables/useAuthState.js'
import {
  formatRefreshTime,
  getBatchProgressPercent,
  getBatchProgressSummary,
  isBatchAutoRefreshable,
} from '@/features/batches/progress'
import { getArchiveDashboardStats, getMyAssignedTasks, listBatches, listArchiveRecords, listPendingRelease, listReviewTasks, listReworkTasks } from '@/api/archive.js'
import { formatDateTime } from '@/utils/datetime'

const router = useRouter()
const authState = useAuthState()
const auth = authState.auth
const authProfile = authState.authProfile

const statsLoading = ref(true)
const tasksLoading = ref(true)
const recentLoading = ref(true)
const loadError = ref('')

const stats = ref({})
const pendingTasks = ref([])
const recentItems = ref([])
const alerts = ref([])
const lastRefreshedAt = ref(null)
const refreshing = ref(false)
const activeBatchItems = ref([])
const activeBatchTotal = ref(null)
const pendingReleaseTotal = ref(null)

const AUTO_REFRESH_MS = 15000
const BATCH_KPI_PAGE_SIZE = 20
let dashboardAutoRefreshTimer = null

const displayName = computed(() =>
  auth.value?.display_name || auth.value?.username || '用户'
)

const isSysAdmin = computed(() => authProfile.value.isSysAdmin)
const isTenantAdmin = computed(() => authProfile.value.isTenantAdmin)
const canImport = computed(() => authProfile.value.hasOperator)
const isSearcher = computed(() => !isSysAdmin.value && !isTenantAdmin.value && !authProfile.value.hasOperator && authProfile.value.hasSearcher)

const greeting = computed(() => {
  const h = new Date().getHours()
  if (h < 12) return '早上好'
  if (h < 18) return '下午好'
  return '晚上好'
})

const todayStr = computed(() =>
  new Date().toLocaleDateString('zh-CN', { year: 'numeric', month: 'long', day: 'numeric', weekday: 'long' })
)

const todoRoute = computed(() => (isSearcher.value ? '/rework/my' : '/tasks'))
const resolvedProcessingTasks = computed(() => {
  const base = Number(stats.value?.processingTasks)
  const derived = activeBatchTotal.value ?? activeBatchItems.value.length
  if (Number.isFinite(base)) {
    return Math.max(base, derived)
  }
  return derived
})
const resolvedPendingRelease = computed(() => {
  if (pendingReleaseTotal.value != null) {
    return pendingReleaseTotal.value
  }
  return stats.value?.pendingRelease ?? 0
})
const activeBatchStageSummary = computed(() => summarizeActiveBatchStages(activeBatchItems.value))
const hasActiveDashboardBatches = computed(() => {
  if (isSearcher.value) return false
  return activeBatchItems.value.length > 0 || Number(stats.value?.processingTasks || 0) > 0
})
const refreshStatusText = computed(() => {
  const stamp = formatRefreshTime(lastRefreshedAt.value)
  if (hasActiveDashboardBatches.value) {
    return stamp ? `${stamp} 更新 · 首页每15s自动刷新` : '首页每15s自动刷新'
  }
  return stamp ? `${stamp} 更新` : ''
})

// KPI cards definition based on role
const kpiCards = computed(() => {
  const s = stats.value
  if (isSysAdmin.value) {
    return [
      { label: '租户总数', value: s.tenants ?? '—', color: 'purple' },
      { label: '今日处理量', value: s.todayTasks ?? '—', color: 'blue' },
      { label: '活跃任务', value: resolvedProcessingTasks.value, color: 'amber', sub: activeBatchStageSummary.value },
      { label: '已完成', value: s.doneBatches ?? '—', color: 'green' },
      { label: 'OCR失败率', value: s.failRate ? `${s.failRate}%` : '—', color: 'red', sub: '近24小时' },
    ]
  }
  if (isTenantAdmin.value) {
    return [
      { label: '待导入批次', value: s.pendingBatches ?? '—', color: 'amber' },
      { label: '处理中合计', value: resolvedProcessingTasks.value, color: 'blue', sub: activeBatchStageSummary.value },
      { label: '待审核确认', value: resolvedPendingRelease.value, color: 'purple', sub: '按放行列表实时重算' },
      { label: '返工中', value: s.reworking ?? '—', color: 'red' },
      { label: '已完成', value: s.doneBatches ?? '—', color: 'green' },
    ]
  }
  if (isSearcher.value) {
    return [
      { label: '最近入库', value: s.recentArchived ?? '—', color: 'green' },
      { label: '我提报的问题', value: s.myReworks ?? '—', color: 'amber' },
      { label: '待跟踪返工', value: s.pendingReworks ?? '—', color: 'red' },
      { label: '可检索卷宗', value: s.totalArchived ?? '—', color: 'blue' },
    ]
  }
  // operator or default
  return [
    { label: '我的待处理任务', value: s.myPendingTasks ?? '—', color: 'amber' },
    { label: '待边界审核', value: s.boundaryTasks ?? '—', color: 'blue' },
    { label: '待字段修正', value: s.metadataTasks ?? '—', color: 'purple' },
    { label: '被退回任务', value: s.rejectedTasks ?? '—', color: 'red' },
  ]
})

function formatTime(ts) {
  if (!ts) return '—'
  const utcTs = typeof ts === 'string' && !ts.endsWith('Z') && !ts.includes('+') ? ts + 'Z' : ts
  const d = new Date(utcTs)
  if (isNaN(d.getTime())) return '—'
  const now = new Date()
  const diffMs = now - d
  if (diffMs < 60000) return '刚刚'
  if (diffMs < 3600000) return `${Math.floor(diffMs / 60000)} 分钟前`
  if (diffMs < 86400000) return `${Math.floor(diffMs / 3600000)} 小时前`
  return d.toLocaleDateString('zh-CN', { month: 'numeric', day: 'numeric' })
}

const _taskTypeLabels = {
  boundary: '边界审核',
  metadata: '著录字段审核',
  ordering: '排序确认',
  final_release: '放行确认',
}
const _reasonPatterns = [
  [/(\d+)\s*docs?\s*need\s*boundary\s*review/i, (m) => `${m[1]} 件文档需要边界审核`],
  [/(\d+)\s*docs?\s*missing\s*fields/i, (m) => `${m[1]} 件文档缺少著录字段`],
  [/multiple\s*docs?\s*with\s*same\s*date\s*(\S+)/i, (m) => `同日期（${m[1]}）文档排序待确认`],
  [/awaiting\s*final\s*approval/i, () => '等待最终放行确认'],
  [/first_doc_in_batch/i, () => '批次首件'],
  [/first_doc_in_group/i, () => '批次首件'],
  [/fallback/i, () => '自动分组回退'],
  [/same_doc_score\s*=\s*([\d.]+)/i, (m) => `连续性评分 ${m[1]}`],
]

function localizeTaskTitle(task) {
  const raw = task.title || task.reason || ''
  if (!raw) return _taskTypeLabels[task.task_type || task.type] || task.batch_id || task.id || '待办任务'
  // Already Chinese
  if (/[\u4e00-\u9fff]/.test(raw) && !/same_doc_score|first_doc|fallback/i.test(raw)) return raw
  // Clean up technical terms in mixed Chinese-English strings
  let result = raw
  for (const [pattern, replacer] of _reasonPatterns) {
    const match = result.match(pattern)
    if (match) {
      result = replacer(match)
      break
    }
  }
  // Strip leftover "same_doc_score=..." suffix
  result = result.replace(/[；;]\s*same_doc_score\s*=\s*[\d.]+/gi, '').trim()
  return result || _taskTypeLabels[task.task_type || task.type] || task.batch_id || '待办任务'
}

function todoDotClass(task) {
  const s = normalizeStatus(task.status || task.type || '')
  if (['processing', 'running', 'human_review'].includes(s)) return 'bg-amber-500'
  if (['pending', 'queued', 'draft'].includes(s)) return 'bg-blue-500'
  return 'bg-slate-400'
}

function normalizeStatus(value) {
  return String(value || '').trim().toLowerCase()
}

function extractItems(data, keys = ['items', 'tasks', 'records']) {
  for (const key of keys) {
    if (Array.isArray(data?.[key])) return data[key]
  }
  if (Array.isArray(data)) return data
  return []
}

function extractTotal(data) {
  if (typeof data?.total === 'number') return data.total
  return extractItems(data).length
}

function getActiveBatchStageLabel(batch) {
  const stages = Array.isArray(batch?.workflow_stages) ? batch.workflow_stages.filter(Boolean) : []
  const processingStage = stages.find((stage) => normalizeStatus(stage?.status) === 'processing')
  if (processingStage?.label) return processingStage.label
  if (normalizeStatus(batch?.status) === 'review_required') return '人工审核'
  return batch?.current_stage || ''
}

function summarizeActiveBatchStages(batches) {
  const counters = new Map()
  for (const batch of batches) {
    const label = getActiveBatchStageLabel(batch)
    if (!label) continue
    counters.set(label, (counters.get(label) || 0) + 1)
  }
  return Array.from(counters.entries())
    .sort((left, right) => right[1] - left[1])
    .slice(0, 3)
    .map(([label, count]) => `${label} ${count}`)
    .join(' · ')
}

function getRecentItemMeta(item) {
  if (isSearcher.value) {
    return `${item.page_count || item.doc_count || 0} 件 · ${formatTime(item.created_at)}`
  }
  return `${item.file_count || item.doc_count || 0} 件 · ${formatTime(item.created_at)}`
}

function getRecentBatchProgress(item) {
  return getBatchProgressPercent(item)
}

function getRecentBatchSummary(item) {
  return getBatchProgressSummary(item)
}

function goTask(task) {
  if (isSearcher.value && (task?.rework_task_id || task?.issue_type)) {
    router.push({
      path: '/rework/my',
      query: { keyword: String(task.id || task.rework_task_id || task.record_id || '') },
    })
    return
  }
  if (['boundary', 'boundary_review', 'ordering', 'order_review'].includes(task.type)) {
    if (!task.id) { router.push('/tasks'); return }
    router.push(`/review/structure/${task.id}`)
  } else if (['metadata', 'metadata_review'].includes(task.type)) {
    if (!task.id) { router.push('/tasks'); return }
    router.push(`/review/catalog/${task.id}`)
  } else if (task.type === 'final_release') {
    if (!task.id) { router.push('/tasks'); return }
    router.push(`/release/console/${task.id}`)
  } else {
    router.push('/tasks')
  }
}

function goItem(item) {
  if (isSearcher.value) {
    const id = item.id ?? item.record_id
    if (!id) return
    router.push(`/archives/${id}`)
  } else {
    const id = item.batch_id || item.id
    if (!id) return
    router.push(`/batches/${id}`)
  }
}

async function loadStats(options = {}) {
  if (!options.silent) {
    statsLoading.value = true
  }
  try {
    const { data } = await getArchiveDashboardStats()
    stats.value = data || {}
    loadError.value = ''
  } catch (err) {
    if (!options.silent) {
      loadError.value = err?.response?.status === 401
        ? '数据服务认证失败，请尝试重新登录。'
        : '工作台数据加载失败，部分统计信息不可用。'
    }
  } finally {
    if (!options.silent) {
      statsLoading.value = false
    }
  }
}

async function loadPendingTaskItems(options = {}) {
  if (!options.silent) {
    tasksLoading.value = true
  }
  try {
    if (isSearcher.value) {
      const { data } = await listReworkTasks({ page: 1, page_size: 50, mine: true })
      const items = extractItems(data)
      pendingTasks.value = items.filter((item) => ['pending', 'processing'].includes(String(item?.status || '').toLowerCase()))
    } else if (isSysAdmin.value || isTenantAdmin.value) {
      const { data } = await listReviewTasks({ status: 'pending', page_size: 20 })
      pendingTasks.value = extractItems(data)
    } else {
      // 操作员：获取所有分配给我的任务，筛选待处理状态
      const { data } = await getMyAssignedTasks({ page_size: 50 })
      const items = extractItems(data)
      pendingTasks.value = items.filter((item) => ['pending', 'human_review', 'processing', 'claimed'].includes(String(item?.status || '').toLowerCase()))
    }
  } catch {
    if (!options.silent) {
      pendingTasks.value = []
    }
  } finally {
    if (!options.silent) {
      tasksLoading.value = false
    }
  }
}

async function loadKpiActivity(options = {}) {
  if (isSearcher.value) {
    activeBatchItems.value = []
    pendingReleaseTotal.value = null
    return
  }

  try {
    const requests = [
      listBatches({ page: 1, page_size: BATCH_KPI_PAGE_SIZE, status: 'processing' }),
      listBatches({ page: 1, page_size: BATCH_KPI_PAGE_SIZE, status: 'review_required' }),
    ]
    if (isTenantAdmin.value || isSysAdmin.value) {
      requests.push(listPendingRelease({ page: 1, page_size: 1 }))
    }

    const [processingRes, reviewRes, releaseRes] = await Promise.all(requests)
    activeBatchTotal.value = extractTotal(processingRes.data) + extractTotal(reviewRes.data)
    const merged = new Map()
    for (const batch of [...extractItems(processingRes.data), ...extractItems(reviewRes.data)]) {
      const key = String(batch?.batch_id || batch?.id || '')
      if (!key) continue
      merged.set(key, batch)
    }
    activeBatchItems.value = Array.from(merged.values()).filter((item) => isBatchAutoRefreshable(item))
    pendingReleaseTotal.value = releaseRes ? extractTotal(releaseRes.data) : null
  } catch {
    if (!options.silent) {
      activeBatchItems.value = []
      activeBatchTotal.value = null
      pendingReleaseTotal.value = null
    }
  }
}

async function loadRecentActivity(options = {}) {
  if (!options.silent) {
    recentLoading.value = true
  }
  try {
    if (isSearcher.value) {
      const { data } = await listArchiveRecords({ page_size: 5, sort: 'newest' })
      recentItems.value = extractItems(data)
    } else {
      const { data } = await listBatches({ page_size: 5, sort: 'newest' })
      recentItems.value = extractItems(data)
    }
  } catch {
    if (!options.silent) {
      recentItems.value = []
    }
  } finally {
    if (!options.silent) {
      recentLoading.value = false
    }
  }
}

function startAutoRefresh() {
  stopAutoRefresh()
  if (!hasActiveDashboardBatches.value) return
  dashboardAutoRefreshTimer = window.setInterval(() => {
    if (!document.hidden) {
      refreshAll({ silent: true })
    }
  }, AUTO_REFRESH_MS)
}

function stopAutoRefresh() {
  if (dashboardAutoRefreshTimer) {
    window.clearInterval(dashboardAutoRefreshTimer)
    dashboardAutoRefreshTimer = null
  }
}

async function refreshAll(options = {}) {
  if (refreshing.value) return
  refreshing.value = true
  try {
    await Promise.all([
      loadStats(options),
      loadPendingTaskItems(options),
      loadKpiActivity(options),
      loadRecentActivity(options),
    ])
    lastRefreshedAt.value = new Date()
  } finally {
    refreshing.value = false
  }
}

async function handleManualRefresh() {
  await refreshAll()
}

watch(hasActiveDashboardBatches, (active) => {
  if (active) {
    startAutoRefresh()
  } else {
    stopAutoRefresh()
  }
})

onMounted(async () => {
  await refreshAll()
})

onBeforeUnmount(() => {
  stopAutoRefresh()
})
</script>
