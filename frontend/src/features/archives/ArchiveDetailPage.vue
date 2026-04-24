<template>
  <AppShell>
    <div class="p-4 h-[calc(100vh-56px)] bg-slate-50/60">
      <div v-if="loadError" class="mb-3 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-2.5">
        <svg class="mt-0.5 h-4 w-4 flex-shrink-0 text-red-400" fill="currentColor" viewBox="0 0 20 20"><path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.28 7.22a.75.75 0 00-1.06 1.06L8.94 10l-1.72 1.72a.75.75 0 101.06 1.06L10 11.06l1.72 1.72a.75.75 0 101.06-1.06L11.06 10l1.72-1.72a.75.75 0 00-1.06-1.06L10 8.94 8.28 7.22z" clip-rule="evenodd"/></svg>
        <span class="text-sm text-red-700">{{ loadError }}</span>
      </div>
      <div v-if="opMsg" class="mb-3 rounded-lg border px-4 py-2.5 text-sm" :class="opMsg.ok ? 'border-green-200 bg-green-50 text-green-700' : 'border-red-200 bg-red-50 text-red-700'">
        {{ opMsg.text }}
      </div>

      <div class="h-full grid grid-cols-[240px_1fr_260px] gap-4">
        <!-- 左侧 -->
        <div class="space-y-3 overflow-y-auto pr-0.5">
          <!-- 卷宗信息卡片 -->
          <section class="rounded-xl border border-slate-200 bg-white px-5 py-4 shadow-sm">
            <div class="flex items-center justify-between">
              <h2 class="text-sm font-bold text-slate-800">卷宗信息</h2>
              <StatusBadge :status="record.status || 'archived'" />
            </div>
            <div class="mt-4 space-y-3">
              <div>
                <p class="text-xs text-slate-400">卷宗 ID</p>
                <p class="mt-0.5 text-sm font-mono text-slate-800">{{ record.record_id || record.id || '-' }}</p>
              </div>
              <div>
                <p class="text-xs text-slate-400">档号</p>
                <p class="mt-0.5 text-sm font-mono text-slate-800">{{ record.archive_no || '-' }}</p>
              </div>
              <div>
                <p class="text-xs text-slate-400">题名</p>
                <p class="mt-0.5 text-sm text-slate-800">{{ record.title || '-' }}</p>
              </div>
              <div>
                <p class="text-xs text-slate-400">归档日期</p>
                <p class="mt-0.5 text-sm text-slate-800">{{ fmt(record.created_at) }}</p>
              </div>
              <!-- 自定义扩展字段 -->
              <template v-if="record.extra_fields && Object.keys(record.extra_fields).length">
                <div v-for="(val, key) in record.extra_fields" :key="key">
                  <p class="text-xs text-slate-400">{{ key }}</p>
                  <p class="mt-0.5 text-sm text-slate-800">{{ val || '-' }}</p>
                </div>
              </template>
            </div>
            <!-- 下载 PDF -->
            <button
              @click="handleDownloadPdf"
              :disabled="downloading || previewKind !== 'pdf'"
              class="mt-5 flex w-full items-center justify-center gap-2 rounded-lg bg-slate-800 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-slate-700 disabled:opacity-40"
            >
              <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5M16.5 12L12 16.5m0 0L7.5 12m4.5 4.5V3"/></svg>
              {{ downloading ? '下载中...' : '下载 PDF' }}
            </button>
          </section>

          <!-- 文档单元卡片 -->
          <section v-if="docUnits.length" class="rounded-xl border border-slate-200 bg-white px-5 py-4 shadow-sm">
            <h2 class="text-sm font-bold text-slate-800">文档单元 ({{ docUnits.length }})</h2>
            <div class="mt-3 space-y-2">
              <div v-for="d in docUnits" :key="d.doc_id || d.id" class="flex items-start gap-2.5 rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-2.5">
                <svg class="mt-0.5 h-5 w-5 flex-shrink-0 text-blue-400" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m2.25 0H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z" /></svg>
                <div class="min-w-0 flex-1">
                  <p class="text-xs font-medium text-slate-700 truncate">{{ d.title || d.metadata?.title || `文档 ${d.sort_index || d.doc_id}` }}</p>
                  <p class="mt-0.5 text-[11px] text-slate-400">{{ d.page_count || '-' }} 页</p>
                </div>
              </div>
            </div>
          </section>
        </div>

        <!-- 中间：PDF 连续预览 -->
        <section class="rounded-xl border border-slate-200 bg-white overflow-hidden shadow-sm flex flex-col">
          <div v-if="searchKeyword" class="flex items-center gap-2 border-b border-amber-200 bg-amber-50 px-4 py-2 flex-shrink-0">
            <svg class="h-4 w-4 text-amber-500 flex-shrink-0" fill="currentColor" viewBox="0 0 20 20"><path fill-rule="evenodd" d="M8 4a4 4 0 100 8 4 4 0 000-8zM2 8a6 6 0 1110.89 3.476l4.817 4.817a1 1 0 01-1.414 1.414l-4.816-4.816A6 6 0 012 8z" clip-rule="evenodd"/></svg>
            <span class="text-xs text-amber-700">搜索关键词：<mark class="rounded bg-amber-200 px-1 font-semibold text-amber-900">{{ searchKeyword }}</mark></span>
            <button @click="clearSearch" class="ml-auto text-xs text-amber-500 hover:text-amber-700">清除</button>
          </div>
          <PdfViewer v-if="previewKind === 'pdf'" :src="pdfUrl" :highlight="searchKeyword" :page="matchPage" class="flex-1 min-h-0" />
          <div v-else-if="previewKind === 'image' && imageUrl" class="flex h-full items-center justify-center bg-[#e8e8e8] p-4">
            <img :src="imageUrl" alt="archive preview" class="max-h-full max-w-full object-contain shadow-lg rounded" />
          </div>
          <PdfViewer v-else :src="null" class="h-full" />
        </section>

        <!-- 右侧：问题反馈 -->
        <section class="rounded-xl border border-slate-200 bg-white px-5 py-4 flex flex-col shadow-sm">
          <div class="flex items-center justify-between">
            <h2 class="text-sm font-bold text-slate-800">问题反馈</h2>
            <svg class="h-4 w-4 text-slate-300" fill="currentColor" viewBox="0 0 20 20"><path fill-rule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a.75.75 0 000 1.5h.253a.25.25 0 01.244.304l-.459 2.066A1.75 1.75 0 0010.747 15H11a.75.75 0 000-1.5h-.253a.25.25 0 01-.244-.304l.459-2.066A1.75 1.75 0 009.253 9H9z" clip-rule="evenodd"/></svg>
          </div>

          <div class="mt-4 flex items-start gap-3 rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-3">
            <svg class="mt-0.5 h-5 w-5 flex-shrink-0 text-slate-400" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 6v6h4.5m4.5 0a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
            <div>
              <p class="text-xs text-slate-400">最近返工状态</p>
              <p class="mt-0.5 text-sm text-slate-700">{{ reworkHint === '暂无' ? '暂无记录' : reworkHint }}</p>
            </div>
          </div>

          <p class="mt-4 text-xs leading-relaxed text-slate-400">如果发现文档内容有误、扫描不清或元数据错误，可在此发起返工流程。</p>

          <div class="mt-auto pt-4">
            <button
              @click="showModal = true"
              class="flex w-full items-center justify-center gap-2 rounded-lg border-2 border-slate-700 px-4 py-2.5 text-sm font-medium text-slate-700 transition hover:bg-slate-50"
            >
              <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126zM12 15.75h.007v.008H12v-.008z"/></svg>
              提报返工
            </button>
          </div>
        </section>
      </div>
    </div>

    <ReworkModal
      v-model="showModal"
      :record-id="String(record.record_id || record.id || route.params.id)"
      @submitted="handleSubmitRework"
    />
  </AppShell>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { formatDateTime } from '@/utils/datetime'

import AppShell from '@/layouts/AppShell.vue'
import StatusBadge from '@/shared/components/StatusBadge.vue'
import PdfViewer from '@/shared/components/PdfViewer.vue'
import ReworkModal from '@/shared/components/ReworkModal.vue'
import { getArchiveRecord, createReworkTask, downloadArchivePdf, exportBatchSearchablePdf, listDocUnits } from '@/api/archive'
import { aiApiUrl } from '@/api/runtime.js'

const route = useRoute()
const router = useRouter()
const searchKeyword = ref(route.query.q || '')
const matchPage = Number(route.query.page) || 1
const showModal = ref(false)
const record = ref({})
const docUnits = ref([])
const versions = ref([])
const loadError = ref('')
const opMsg = ref(null)
const downloading = ref(false)

const previewKind = computed(() => {
  const explicitKind = String(record.value.preview_kind || '').trim().toLowerCase()
  if (explicitKind && explicitKind !== 'none') return explicitKind
  if (record.value.pdf_url || docUnits.value[0]?.pdf_url) return 'pdf'
  if (record.value.batch_id) return 'pdf'
  if (record.value.file_url || docUnits.value[0]?.preview_url) return 'image'
  return 'none'
})

const pdfUrl = computed(() => {
  if (previewKind.value !== 'pdf') return null
  if (record.value.pdf_url) return record.value.pdf_url
  if (docUnits.value[0]?.pdf_url) return docUnits.value[0].pdf_url
  if (record.value.batch_id) {
    return aiApiUrl(`/api/archive/batches/${encodeURIComponent(record.value.batch_id)}/searchable-pdf?include_stamp=true`)
  }
  const id = record.value.record_id || record.value.id || route.params.id
  if (id) return `/api/archive-control/archive-records/${id}/pdf`
  return null
})
const reworkHint = computed(() => record.value.last_rework_status || '暂无')

const imageUrl = computed(() => {
  if (previewKind.value !== 'image') return ''
  return record.value.file_url || docUnits.value[0]?.preview_url || ''
})

function fmt(v) {
  return formatDateTime(v)
}

async function load() {
  loadError.value = ''
  try {
    const res = await getArchiveRecord(route.params.id)
    record.value = res.data || {}
    docUnits.value = record.value.doc_units || record.value.docs || []
    versions.value = record.value.versions || record.value.doc_versions || []
    if (!docUnits.value.length && record.value.batch_id) {
      try {
        const docsRes = await listDocUnits(record.value.batch_id)
        const items = Array.isArray(docsRes.data?.items) ? docsRes.data.items : []
        docUnits.value = items
      } catch (detailError) {
        console.warn('加载归档文档单元失败', detailError)
      }
    }
  } catch (e) {
    loadError.value = e?.response?.data?.detail || '加载归档详情失败，请稍后重试。'
    console.error('加载归档详情失败', e)
  }
}

async function handleDownloadPdf() {
  if (previewKind.value !== 'pdf') {
    opMsg.value = { ok: false, text: 'PDF 尚未生成，当前记录仅支持图片预览或暂无预览。' }
    return
  }
  downloading.value = true
  opMsg.value = null
  try {
    const res = record.value.batch_id
      ? await exportBatchSearchablePdf(record.value.batch_id, { includeStamp: true })
      : await downloadArchivePdf(record.value.record_id || record.value.id || route.params.id)
    const blob = new Blob([res.data], { type: 'application/pdf' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${record.value.title || record.value.record_id || 'archive'}.pdf`
    a.click()
    URL.revokeObjectURL(url)
    opMsg.value = { ok: true, text: 'PDF 下载成功' }
  } catch (e) {
    opMsg.value = { ok: false, text: '下载失败：' + (e?.response?.data?.detail || e.message || '未知错误') }
  } finally {
    downloading.value = false
  }
}

async function handleSubmitRework(payload) {
  try {
    await createReworkTask({
      record_id: record.value.record_id || record.value.id || route.params.id,
      ...payload,
    })
    showModal.value = false
    opMsg.value = { ok: true, text: '返工提报已提交' }
    await load()
  } catch (e) {
    opMsg.value = { ok: false, text: '提报失败：' + (e?.response?.data?.detail || e.message || '未知错误') }
    console.error('提报返工失败', e)
  }
}

function clearSearch() {
  searchKeyword.value = ''
  router.replace({ path: route.path })
}

onMounted(load)
</script>
