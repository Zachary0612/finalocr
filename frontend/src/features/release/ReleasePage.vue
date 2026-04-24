<template>
  <AppShell>
    <div class="flex flex-1 flex-col gap-5 px-6 pt-6 pb-4 animate-slide-up">
      <div class="flex items-center justify-between gap-3">
        <div>
          <h1 class="text-[22px] font-bold text-[var(--gov-text)]">入库发布确认</h1>
          <p class="mt-1 text-[13px] text-[var(--gov-text-muted)]">审核并确认批次入库发布。</p>
        </div>
        <div class="flex items-center gap-2">
          <span v-if="refreshStatusText" class="hidden text-xs text-[var(--gov-text-muted)] md:inline">{{ refreshStatusText }}</span>
          <button @click="handleManualRefresh" class="inline-flex items-center gap-1.5 rounded-lg border border-[var(--gov-border)] bg-white px-3 py-1.5 text-xs font-medium text-[var(--gov-text-muted)] transition hover:bg-slate-50 hover:border-[var(--gov-border-strong)]">
            <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M16.023 9.348h4.992v-.001M2.985 19.644v-4.992m0 0h4.992m-4.993 0l3.181 3.183a8.25 8.25 0 0013.803-3.7M4.031 9.865a8.25 8.25 0 0113.803-3.7l3.181 3.182m0-4.991v4.99"/>
            </svg>
            刷新
          </button>
          <button v-if="canManageRelease" @click="handleExport" :disabled="!selectedRow || exporting" class="px-3 py-1.5 text-sm border border-[var(--gov-primary)] text-[var(--gov-primary)] rounded-md hover:bg-blue-50 transition disabled:opacity-40">
            {{ exporting ? '导出中…' : '导出终审 PDF' }}
          </button>
        </div>
      </div>

      <!-- 批次概览 -->
      <div v-if="overview" class="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div class="rounded-lg border border-[var(--gov-border)] bg-white p-3 text-center">
          <p class="text-xs text-[var(--gov-text-muted)]">总页数</p>
          <p class="text-lg font-semibold text-[var(--gov-text)]">{{ overview.total_pages ?? '-' }}</p>
        </div>
        <div class="rounded-lg border border-[var(--gov-border)] bg-white p-3 text-center">
          <p class="text-xs text-[var(--gov-text-muted)]">文档单元数</p>
          <p class="text-lg font-semibold text-[var(--gov-text)]">{{ overview.doc_count ?? '-' }}</p>
        </div>
        <div class="rounded-lg border border-[var(--gov-border)] bg-white p-3 text-center">
          <p class="text-xs text-[var(--gov-text-muted)]">待审段数</p>
          <p class="text-lg font-semibold text-amber-600">{{ overview.pending_reviews ?? '-' }}</p>
        </div>
        <div class="rounded-lg border border-[var(--gov-border)] bg-white p-3 text-center">
          <p class="text-xs text-[var(--gov-text-muted)]">未关闭返工</p>
          <p class="text-lg font-semibold" :class="(overview.open_rework ?? 0) > 0 ? 'text-red-600' : 'text-green-600'">{{ overview.open_rework ?? '-' }}</p>
        </div>
      </div>

      <!-- 风险摘要 -->
      <div v-if="risks.length" class="rounded-lg border border-amber-200 bg-amber-50 p-3">
        <p class="text-xs font-semibold text-amber-700 mb-1">风险提示</p>
        <ul class="list-disc list-inside text-sm text-amber-700 space-y-0.5">
          <li v-for="(r, i) in risks" :key="i">{{ r }}</li>
        </ul>
      </div>

      <DataTable
        :columns="columns"
        :rows="rows"
        :total="total"
        :page="page"
        :page-size="pageSize"
        :loading="loading"
        row-key="id"
        @page-change="onPageChange"
      >
        <template #filters>
          <div class="flex gap-3 items-center flex-wrap">
            <select v-model="status" @change="reload" class="gov-select text-sm">
              <option value="">全部状态</option>
              <option value="human_review">待确认</option>
              <option value="processing">处理中</option>
              <option value="rejected">已驳回</option>
              <option value="done">已发布</option>
            </select>
            <button @click="reload" class="gov-btn text-sm">刷新</button>
          </div>
        </template>

        <template #cell-type="{ value }">
          <span class="text-sm text-[var(--gov-text)]">{{ taskTypeLabel(value) }}</span>
        </template>

        <template #cell-status="{ value }">
          <StatusBadge :status="value" />
        </template>

        <template #cell-created_at="{ value }">
          <span class="text-sm text-[var(--gov-text-muted)]">{{ fmt(value) }}</span>
        </template>

        <template #actions="{ row }">
          <div class="flex gap-2 justify-end">
            <button @click="selectRow(row)" class="text-xs text-[var(--gov-primary)] hover:underline">详情</button>
            <button v-if="canManageRelease && !['done','rejected'].includes(row.status)" @click="approve(row)" :disabled="submittingId === row.id" class="text-xs text-green-600 hover:underline disabled:opacity-50">发布</button>
            <button v-if="canManageRelease && !['done','rejected'].includes(row.status)" @click="askReject(row)" :disabled="submittingId === row.id" class="text-xs text-red-600 hover:underline disabled:opacity-50">驳回</button>
          </div>
        </template>
      </DataTable>

      <div v-if="loadError" class="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">
        {{ loadError }}
      </div>

      <div v-if="opMsg" class="rounded-md border p-3 text-sm" :class="opMsg.ok ? 'border-green-200 bg-green-50 text-green-700' : 'border-red-200 bg-red-50 text-red-700'">
        {{ opMsg.text }}
      </div>
    </div>

    <!-- 驳回弹窗 -->
    <div v-if="rejectingRow" class="gov-modal-backdrop">
      <div class="gov-modal-panel w-[460px] p-5">
        <h3 class="text-base font-semibold text-[var(--gov-text)]">驳回发布</h3>
        <p class="text-sm text-[var(--gov-text-muted)] mt-1">#{{ rejectingRow.id }}</p>
        <textarea v-model="rejectReason" rows="3" class="mt-4 w-full gov-filter-input text-sm resize-none" placeholder="请输入驳回原因"></textarea>
        <div class="mt-4 flex justify-end gap-2">
          <button @click="cancelReject" class="px-4 py-2 border border-[var(--gov-border)] rounded-md text-sm text-[var(--gov-text-muted)] hover:bg-slate-50 transition">取消</button>
          <button @click="confirmReject" :disabled="!rejectReason.trim()" class="px-4 py-2 bg-red-600 text-white rounded-md text-sm disabled:opacity-50 hover:bg-red-700 transition">确认驳回</button>
        </div>
      </div>
    </div>

    <!-- 详情抽屉 -->
    <DetailDrawer v-model="showDrawer" title="发布任务详情">
      <div v-if="selectedRow" class="space-y-4">
        <div class="grid grid-cols-2 gap-3 text-sm">
          <div>
            <p class="text-xs text-[var(--gov-text-muted)]">任务ID</p>
            <p class="mt-0.5 font-mono text-[var(--gov-text)]">{{ selectedRow.id }}</p>
          </div>
          <div>
            <p class="text-xs text-[var(--gov-text-muted)]">批次ID</p>
            <p class="mt-0.5 font-mono text-[var(--gov-text)]">{{ selectedRow.batch_id || '-' }}</p>
          </div>
          <div>
            <p class="text-xs text-[var(--gov-text-muted)]">类型</p>
            <p class="mt-0.5 text-[var(--gov-text)]">{{ taskTypeLabel(selectedRow.type) }}</p>
          </div>
          <div>
            <p class="text-xs text-[var(--gov-text-muted)]">状态</p>
            <StatusBadge :status="selectedRow.status" />
          </div>
          <div>
            <p class="text-xs text-[var(--gov-text-muted)]">创建时间</p>
            <p class="mt-0.5 text-[var(--gov-text)]">{{ fmt(selectedRow.created_at) }}</p>
          </div>
          <div>
            <p class="text-xs text-[var(--gov-text-muted)]">文档数</p>
            <p class="mt-0.5 text-[var(--gov-text)]">{{ selectedRow.doc_count ?? '-' }}</p>
          </div>
          <div class="col-span-2">
            <p class="text-xs text-[var(--gov-text-muted)]">备注</p>
            <p class="mt-0.5 text-[var(--gov-text)]">{{ selectedRow.note || selectedRow.remark || '-' }}</p>
          </div>
        </div>

        <!-- 归档字段明细 -->
        <div class="border-t border-[var(--gov-border)] pt-3">
          <h4 class="text-sm font-semibold text-[var(--gov-text)] mb-2">归档字段明细</h4>
          <div v-if="archiveFieldsLoading" class="text-xs text-[var(--gov-text-muted)] py-2">加载中...</div>
          <div v-else-if="!archiveFields.length" class="text-xs text-[var(--gov-text-muted)] py-2">暂无归档字段数据</div>
          <div v-else class="space-y-3 max-h-[400px] overflow-y-auto pr-1">
            <div v-for="(rec, idx) in archiveFields" :key="rec.id || idx" class="rounded-lg border border-[var(--gov-border)] bg-slate-50/50 p-3">
              <p class="text-xs font-semibold text-[var(--gov-primary)] mb-2">{{ rec.archive_no || `文档 ${idx + 1}` }}</p>
              <div class="grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs">
                <div><span class="text-[var(--gov-text-muted)]">题名：</span><span class="text-[var(--gov-text)]">{{ rec.title || '-' }}</span></div>
                <div><span class="text-[var(--gov-text-muted)]">文号：</span><span class="text-[var(--gov-text)]">{{ rec.doc_no || '-' }}</span></div>
                <div><span class="text-[var(--gov-text-muted)]">责任者：</span><span class="text-[var(--gov-text)]">{{ rec.responsible || '-' }}</span></div>
                <div><span class="text-[var(--gov-text-muted)]">日期：</span><span class="text-[var(--gov-text)]">{{ rec.date || '-' }}</span></div>
                <div><span class="text-[var(--gov-text-muted)]">页数：</span><span class="text-[var(--gov-text)]">{{ rec.page_count || rec.pages || '-' }}</span></div>
                <div><span class="text-[var(--gov-text-muted)]">密级：</span><span class="text-[var(--gov-text)]">{{ rec.classification || '-' }}</span></div>
                <div><span class="text-[var(--gov-text-muted)]">保管期限：</span><span class="text-[var(--gov-text)]">{{ rec.preservation_period || '-' }}</span></div>
                <div><span class="text-[var(--gov-text-muted)]">存放路径：</span><span class="text-[var(--gov-text)] break-all">{{ rec.storage_path || '-' }}</span></div>
                <div class="col-span-2"><span class="text-[var(--gov-text-muted)]">备注：</span><span class="text-[var(--gov-text)]">{{ rec.remarks || '-' }}</span></div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </DetailDrawer>
  </AppShell>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { formatDateTime } from '@/utils/datetime'

import AppShell from '@/layouts/AppShell.vue'
import DataTable from '@/shared/components/DataTable.vue'
import DetailDrawer from '@/shared/components/DetailDrawer.vue'
import StatusBadge from '@/shared/components/StatusBadge.vue'
import { useAuthState } from '@/composables/useAuthState'
import { listPendingRelease, releaseBatch, rejectRelease, exportBatchFinalPdf, listArchiveRecords, listDocUnits } from '@/api/archive'
import { formatRefreshTime } from '@/features/batches/progress'

const { authProfile } = useAuthState()

const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const status = ref('')
const loading = ref(false)
const submittingId = ref(null)
const loadError = ref('')
const exporting = ref(false)

const rejectingRow = ref(null)
const rejectReason = ref('')
const opMsg = ref(null)

const showDrawer = ref(false)
const selectedRow = ref(null)
const overview = ref(null)
const archiveFields = ref([])
const archiveFieldsLoading = ref(false)
const lastRefreshedAt = ref(null)

const AUTO_REFRESH_MS = 15000
const ACTIVE_RELEASE_STATUSES = new Set(['human_review', 'processing', 'pending', 'claimed', 'running'])
let releaseAutoRefreshTimer = null
let releaseLoadInFlight = false

const canManageRelease = computed(() => authProfile.value.isTenantAdmin)

const shouldPollReleases = computed(() => {
  const selectedStatus = String(status.value || '').trim().toLowerCase()
  if (!selectedStatus || ACTIVE_RELEASE_STATUSES.has(selectedStatus)) {
    return true
  }
  return rows.value.some((row) => ACTIVE_RELEASE_STATUSES.has(String(row?.status || '').trim().toLowerCase()))
})

const refreshStatusText = computed(() => {
  const stamp = formatRefreshTime(lastRefreshedAt.value)
  if (shouldPollReleases.value) {
    return stamp ? `${stamp} 更新 · 放行列表每15s自动刷新` : '放行列表每15s自动刷新'
  }
  return stamp ? `${stamp} 更新` : ''
})

const TASK_TYPE_LABELS = {
  final_release: '最终放行',
  metadata_review: '著录审核',
  boundary_review: '分件审核',
  order_review: '排序审核',
  release: '放行',
}

function taskTypeLabel(type) {
  return TASK_TYPE_LABELS[type] || type || '-'
}

const columns = [
  { key: 'id', label: '任务ID', width: '140px', mono: true },
  { key: 'batch_id', label: '批次ID', width: '180px' },
  { key: 'type', label: '类型', width: '120px' },
  { key: 'status', label: '状态', width: '120px' },
  { key: 'created_at', label: '创建时间', width: '170px' },
]

function fmt(v) {
  return formatDateTime(v)
}

// 风险摘要
const risks = computed(() => {
  if (!overview.value) return []
  const out = []
  if ((overview.value.open_rework ?? 0) > 0) out.push(`${overview.value.open_rework} 条未关闭返工任务`)
  if ((overview.value.low_confidence_fields ?? 0) > 0) out.push(`${overview.value.low_confidence_fields} 个字段置信度偏低 (<60%)`)
  if ((overview.value.unconfirmed_tags ?? 0) > 0) out.push(`${overview.value.unconfirmed_tags} 个标签未确认`)
  return out
})

function extractRows(data) {
  if (Array.isArray(data?.items)) return data.items
  if (Array.isArray(data?.tasks)) return data.tasks
  if (Array.isArray(data)) return data
  return []
}

function syncSelectedRow(nextRows) {
  if (!selectedRow.value?.id) return
  const nextSelected = nextRows.find((row) => String(row.id) === String(selectedRow.value.id))
  if (nextSelected) {
    selectedRow.value = nextSelected
  }
}

async function load(options = {}) {
  if (releaseLoadInFlight) return
  releaseLoadInFlight = true
  if (!options.silent) {
    loading.value = true
  }
  loadError.value = ''
  try {
    const res = await listPendingRelease({
      page: page.value,
      page_size: pageSize.value,
      status: status.value || undefined,
    })
    const data = res.data || {}
    rows.value = extractRows(data)
    total.value = data.total || rows.value.length
    syncSelectedRow(rows.value)
    // 如果后端返回 overview 字段则展示
    if (data.overview) overview.value = data.overview
    lastRefreshedAt.value = new Date()
  } catch (e) {
    console.error('加载发布列表失败', e)
    loadError.value = '加载发布列表失败，请稍后重试。'
    rows.value = []
    total.value = 0
  } finally {
    if (!options.silent) {
      loading.value = false
    }
    releaseLoadInFlight = false
  }
}

function startAutoRefresh() {
  stopAutoRefresh()
  if (!shouldPollReleases.value) return
  releaseAutoRefreshTimer = window.setInterval(() => {
    if (!document.hidden && !rejectingRow.value && !submittingId.value && !showDrawer.value && !exporting.value) {
      load({ silent: true })
    }
  }, AUTO_REFRESH_MS)
}

function stopAutoRefresh() {
  if (releaseAutoRefreshTimer) {
    window.clearInterval(releaseAutoRefreshTimer)
    releaseAutoRefreshTimer = null
  }
}

function reload() {
  page.value = 1
  load()
}

async function handleManualRefresh() {
  await load()
}

function onPageChange(p) {
  page.value = p
  load()
}

async function selectRow(row) {
  selectedRow.value = row
  showDrawer.value = true
  archiveFields.value = []
  if (row.batch_id) {
    archiveFieldsLoading.value = true
    try {
      // 优先从归档记录加载
      const res = await listArchiveRecords({ batch_id: row.batch_id, page_size: 200 })
      let items = res.data?.items || []
      // 归档记录为空时，从文档版本 metadata 回退加载
      if (!items.length) {
        try {
          const docsRes = await listDocUnits(row.batch_id)
          const docs = Array.isArray(docsRes.data?.items) ? docsRes.data.items : []
          items = docs.map((doc) => ({
            id: doc.doc_id || doc.id,
            archive_no: doc.archive_no || doc.metadata?.archive_no || doc.fields?.archive_no || '',
            title: doc.title || doc.metadata?.title || doc.fields?.title || '',
            doc_no: doc.metadata?.doc_no || doc.fields?.doc_no || '',
            responsible: doc.metadata?.responsible || doc.metadata?.responsible_party || doc.fields?.responsible || '',
            date: doc.metadata?.date || doc.fields?.date || '',
            page_count: doc.page_count || doc.pages || '',
            classification: doc.metadata?.classification || doc.fields?.classification || '',
            preservation_period: doc.metadata?.preservation_period || doc.fields?.preservation_period || '',
            storage_path: doc.storage_path || doc.metadata?.storage_path || doc.fields?.storage_path || '',
            remarks: doc.metadata?.remarks || doc.fields?.remarks || '',
          }))
        } catch (docErr) {
          console.warn('从文档版本加载元数据失败', docErr)
        }
      }
      archiveFields.value = items
    } catch (e) {
      console.error('加载归档字段失败', e)
    } finally {
      archiveFieldsLoading.value = false
    }
  }
}

async function approve(row) {
  submittingId.value = row.id
  opMsg.value = null
  try {
    await releaseBatch(row.id)
    opMsg.value = { ok: true, text: '发布成功' }
    await load()
  } catch (e) {
    console.error('发布失败', e)
    opMsg.value = { ok: false, text: '发布失败：' + (e?.response?.data?.detail || e.message || '未知错误') }
  } finally {
    submittingId.value = null
  }
}

function askReject(row) {
  rejectingRow.value = row
  rejectReason.value = ''
}

function cancelReject() {
  rejectingRow.value = null
  rejectReason.value = ''
}

async function confirmReject() {
  if (!rejectingRow.value || !rejectReason.value.trim()) return
  submittingId.value = rejectingRow.value.id
  opMsg.value = null
  try {
    await rejectRelease(rejectingRow.value.id, rejectReason.value.trim())
    opMsg.value = { ok: true, text: '已驳回' }
    cancelReject()
    await load()
  } catch (e) {
    console.error('驳回失败', e)
    opMsg.value = { ok: false, text: '驳回失败：' + (e?.response?.data?.detail || e.message || '未知错误') }
  } finally {
    submittingId.value = null
  }
}

async function handleExport() {
  if (!selectedRow.value?.batch_id) {
    opMsg.value = { ok: false, text: '请先选择一个发布任务查看详情' }
    return
  }
  exporting.value = true
  opMsg.value = null
  try {
    await exportBatchFinalPdf(selectedRow.value.batch_id)
    opMsg.value = { ok: true, text: '终审 PDF 导出请求已提交' }
  } catch (e) {
    console.error('导出终审 PDF 失败', e)
    opMsg.value = { ok: false, text: '导出失败：' + (e?.response?.data?.detail || e.message || '未知错误') }
  } finally {
    exporting.value = false
  }
}

watch(shouldPollReleases, (active) => {
  if (active) {
    startAutoRefresh()
  } else {
    stopAutoRefresh()
  }
})

onMounted(load)

onBeforeUnmount(() => {
  stopAutoRefresh()
})
</script>
