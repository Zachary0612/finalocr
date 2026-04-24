<template>
  <AppShell>
    <div class="flex flex-1 flex-col gap-5 px-6 pt-6 pb-4 animate-slide-up">
      <div>
        <h1 class="text-[22px] font-bold text-[var(--gov-text)]">卷宗检索</h1>
        <p class="mt-1 text-[13px] text-[var(--gov-text-muted)]">按题名、文号、关键词等检索已入库卷宗，支持全文内容搜索。</p>
      </div>

      <DataTable
        :columns="columns"
        :rows="rows"
        :total="total"
        :page="page"
        :page-size="pageSize"
        :loading="loading"
        row-key="record_id"
        clickable
        @row-click="openDetail"
        @page-change="onPageChange"
      >
        <template #filters>
          <div class="flex flex-wrap gap-3 items-center">
            <div class="relative">
              <input
                v-model.trim="filters.q"
                @keyup.enter="reload"
                :placeholder="searchMode === 'fulltext' ? '搜索文档内容...' : '题名 / 文号 / 责任者 / 关键词'"
                class="gov-filter-input text-sm w-[300px] pr-20"
              />
              <button
                @click="toggleSearchMode"
                class="absolute right-1 top-1/2 -translate-y-1/2 rounded px-2 py-0.5 text-[11px] font-medium transition"
                :class="searchMode === 'fulltext' ? 'bg-blue-500 text-white' : 'bg-slate-100 text-slate-500 hover:bg-slate-200'"
              >
                {{ searchMode === 'fulltext' ? '全文' : '元数据' }}
              </button>
            </div>
            <input
              v-model.trim="filters.docNo"
              @keyup.enter="reload"
              placeholder="按文号筛选"
              class="gov-filter-input text-sm w-[180px]"
            />
            <select v-model="filters.classification" class="gov-select text-sm">
              <option value="">全部密级</option>
              <option value="公开">公开</option>
              <option value="内部">内部</option>
              <option value="秘密">秘密</option>
              <option value="机密">机密</option>
              <option value="绝密">绝密</option>
            </select>
            <input
              v-model.trim="filters.preservationPeriod"
              @keyup.enter="reload"
              placeholder="保管期限 / 代码"
              class="gov-filter-input text-sm w-[160px]"
            />
            <input
              v-model.trim="filters.storagePath"
              @keyup.enter="reload"
              placeholder="存放路径"
              class="gov-filter-input text-sm w-[220px]"
            />
            <input v-model="filters.dateFrom" type="date" class="gov-filter-input text-sm" />
            <input v-model="filters.dateTo" type="date" class="gov-filter-input text-sm" />
            <button @click="reload" class="gov-btn text-sm">检索</button>
            <button @click="reset" class="text-sm text-[var(--gov-text-muted)] hover:text-[var(--gov-text)]">重置</button>
          </div>
        </template>

        <template #cell-title="{ value }">
          <span class="block max-w-[420px] truncate" :title="value || '-'">
            <template v-for="(segment, index) in highlightSegments(value)" :key="index">
              <mark v-if="segment.match" class="rounded bg-amber-100 px-0.5 text-inherit">{{ segment.text }}</mark>
              <span v-else>{{ segment.text }}</span>
            </template>
          </span>
        </template>

        <template #cell-archive_no="{ value }">
          <span class="block truncate font-mono">
            <template v-for="(segment, index) in highlightSegments(value)" :key="index">
              <mark v-if="segment.match" class="rounded bg-amber-100 px-0.5 text-inherit">{{ segment.text }}</mark>
              <span v-else>{{ segment.text }}</span>
            </template>
          </span>
        </template>

        <template #cell-doc_no="{ value }">
          <span class="block truncate font-mono">
            <template v-for="(segment, index) in highlightSegments(value)" :key="index">
              <mark v-if="segment.match" class="rounded bg-amber-100 px-0.5 text-inherit">{{ segment.text }}</mark>
              <span v-else>{{ segment.text }}</span>
            </template>
          </span>
        </template>

        <template #cell-responsible="{ value }">
          <span class="block max-w-[170px] truncate" :title="value || '-'">
            <template v-for="(segment, index) in highlightSegments(value)" :key="index">
              <mark v-if="segment.match" class="rounded bg-amber-100 px-0.5 text-inherit">{{ segment.text }}</mark>
              <span v-else>{{ segment.text }}</span>
            </template>
          </span>
        </template>

        <template #cell-classification="{ value }">
          <span class="text-sm text-[var(--gov-text)]">{{ value || '-' }}</span>
        </template>

        <template #cell-page_count="{ value, row }">
          <span class="font-mono text-xs text-[var(--gov-text)]">{{ formatPages(value, row) }}</span>
        </template>

        <template #cell-date="{ value }">
          <span class="font-mono text-xs text-[var(--gov-text-muted)]">{{ formatRecordDate(value) }}</span>
        </template>

        <template #cell-snippet="{ value }">
          <span v-if="value" class="block max-w-[420px] truncate text-xs text-slate-500" :title="value">
            <template v-for="(segment, index) in highlightSegments(value)" :key="index">
              <mark v-if="segment.match" class="rounded bg-amber-100 px-0.5 text-inherit">{{ segment.text }}</mark>
              <span v-else>{{ segment.text }}</span>
            </template>
          </span>
          <span v-else class="text-xs text-slate-300">-</span>
        </template>

        <template #cell-extra_fields="{ row }">
          <span v-if="row.extra_fields && Object.keys(row.extra_fields).length" class="flex flex-wrap gap-1">
            <span
              v-for="(val, key) in row.extra_fields"
              :key="key"
              class="inline-block rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] text-indigo-600 max-w-[180px] truncate"
              :title="`${key}: ${val}`"
            >{{ key }}:{{ val }}</span>
          </span>
          <span v-else class="text-xs text-slate-300">-</span>
        </template>

        <template #cell-created_at="{ value }">
          <span class="font-mono text-xs text-[var(--gov-text-muted)]">{{ fmt(value) }}</span>
        </template>

        <template #actions="{ row }">
          <button @click.stop="openDetail(row)" class="text-xs text-[var(--gov-primary)] hover:underline">查看详情</button>
        </template>
      </DataTable>

      <div v-if="loadError" class="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
        {{ loadError }}
      </div>
    </div>
  </AppShell>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import dayjs from 'dayjs'
import { formatDateTime } from '@/utils/datetime'

import AppShell from '@/layouts/AppShell.vue'
import DataTable from '@/shared/components/DataTable.vue'
import { listArchiveRecords, fulltextSearch } from '@/api/archive'

const route = useRoute()
const router = useRouter()

const baseColumns = [
  { key: 'archive_no', label: '档号', width: '190px', mono: true },
  { key: 'doc_no', label: '文号', width: '160px', mono: true },
  { key: 'title', label: '题名', width: '320px' },
  { key: 'responsible', label: '责任人', width: '140px' },
  { key: 'classification', label: '密级', width: '80px' },
  { key: 'page_count', label: '页数', width: '70px' },
  { key: 'date', label: '日期', width: '120px' },
  { key: 'extra_fields', label: '扩展字段', width: '200px' },
  { key: 'batch_id', label: '批次ID', width: '200px', mono: true },
  { key: 'created_at', label: '入库时间', width: '140px' },
]

const columns = computed(() => {
  if (searchMode.value === 'fulltext') {
    const cols = [...baseColumns]
    cols.splice(3, 0, { key: 'snippet', label: '匹配内容', width: '420px' })
    return cols
  }
  return baseColumns
})

const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const loading = ref(false)
const loadError = ref('')
const searchMode = ref(route.query.mode === 'fulltext' ? 'fulltext' : 'metadata')

const filters = ref({ q: route.query.q || '', docNo: '', classification: '', preservationPeriod: '', storagePath: '', dateFrom: '', dateTo: '' })

function toggleSearchMode() {
  searchMode.value = searchMode.value === 'fulltext' ? 'metadata' : 'fulltext'
  if (filters.value.q) reload()
}

function fmt(val) {
  return formatDateTime(val)
}

function formatRecordDate(val) {
  if (!val) return '-'
  const parsed = dayjs(val)
  return parsed.isValid() ? parsed.format('YYYY-MM-DD') : String(val)
}

function formatPages(value, row = {}) {
  const candidate = value ?? row.pages ?? row.pageCount ?? row.page_count
  const numeric = Number(candidate)
  if (Number.isFinite(numeric) && numeric > 0) return String(numeric)
  return candidate ? String(candidate) : '-'
}

function escapeRegExp(value) {
  return String(value || '').replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

function highlightSegments(value) {
  const text = String(value || '')
  const keyword = String(filters.value.q || '').trim()
  if (!keyword || !text) {
    return [{ text, match: false }]
  }
  const pattern = new RegExp(`(${escapeRegExp(keyword)})`, 'ig')
  return text
    .split(pattern)
    .filter((segment) => segment.length > 0)
    .map((segment) => ({ text: segment, match: segment.toLowerCase() === keyword.toLowerCase() }))
}

function buildParams() {
  return {
    page: page.value,
    page_size: pageSize.value,
    q: filters.value.q || undefined,
    doc_no: filters.value.docNo || undefined,
    classification: filters.value.classification || undefined,
    preservation_period: filters.value.preservationPeriod || undefined,
    storage_path: filters.value.storagePath || undefined,
    date_from: filters.value.dateFrom || undefined,
    date_to: filters.value.dateTo || undefined,
  }
}

function extractRows(data) {
  if (Array.isArray(data?.items)) return data.items
  if (Array.isArray(data?.records)) return data.records
  if (Array.isArray(data)) return data
  return []
}

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    let res
    // 全文模式 + 有关键词 → 调用全文搜索（OCR 内容 + 元数据）
    if (searchMode.value === 'fulltext' && filters.value.q) {
      try {
        res = await fulltextSearch(filters.value.q, page.value, pageSize.value)
      } catch (ftErr) {
        console.warn('全文搜索不可用，回退到元数据搜索', ftErr)
        searchMode.value = 'metadata'
        res = await listArchiveRecords(buildParams())
      }
    } else {
      res = await listArchiveRecords(buildParams())
    }
    const data = res.data || {}
    rows.value = extractRows(data)
    total.value = data.total || rows.value.length
  } catch (e) {
    console.error('加载归档列表失败', e)
    loadError.value = '加载归档列表失败，请稍后重试。'
    rows.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function reload() {
  // 有关键词时自动切换到全文模式
  if (filters.value.q && searchMode.value === 'metadata') {
    searchMode.value = 'fulltext'
  }
  page.value = 1
  load()
}

function reset() {
  filters.value = { q: '', docNo: '', classification: '', preservationPeriod: '', storagePath: '', dateFrom: '', dateTo: '' }
  searchMode.value = 'metadata'
  reload()
}

function onPageChange(p) {
  page.value = p
  load()
}

function openDetail(row) {
  const id = row.record_id || row.id
  if (!id) return
  const query = {}
  if (filters.value.q) query.q = filters.value.q
  if (row.match_page != null) query.page = String(row.match_page + 1)
  router.push({ path: `/archives/${id}`, query })
}

watch(
  () => route.query,
  (newQuery) => {
    const q = newQuery.q || ''
    const mode = newQuery.mode === 'fulltext' ? 'fulltext' : searchMode.value
    const changed = q !== filters.value.q || mode !== searchMode.value
    if (changed) {
      filters.value.q = q
      searchMode.value = mode
      page.value = 1
      load()
    }
  },
)

onMounted(load)
</script>
