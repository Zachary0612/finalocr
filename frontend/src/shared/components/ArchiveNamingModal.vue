<template>
  <transition
    enter-active-class="transition duration-150 ease-out"
    enter-from-class="opacity-0"
    enter-to-class="opacity-100"
    leave-active-class="transition duration-100 ease-in"
    leave-from-class="opacity-100"
    leave-to-class="opacity-0"
  >
    <div v-if="modelValue" class="gov-modal-backdrop" @click.self="$emit('update:modelValue', false)">
      <div class="gov-modal-panel w-full max-w-4xl max-h-[90vh] flex flex-col" @click.stop>
        <!-- Header -->
        <div class="flex items-center justify-between border-b border-[var(--gov-border)] px-6 py-4 bg-gradient-to-r from-blue-50 to-white flex-shrink-0">
          <div>
            <h3 class="text-base font-semibold text-[var(--gov-text)]">
              {{ allHaveArchive ? '档号确认' : '档号命名' }}
            </h3>
            <p class="mt-0.5 text-xs text-slate-400">
              {{ allHaveArchive ? '文件已包含档号命名，确认后将直接生成五级目录树' : '为每个文档设置全宗代码、年度、保管期限，件号自动递增' }}
            </p>
          </div>
          <button class="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 transition-colors" @click="$emit('update:modelValue', false)">
            <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        <!-- Loading -->
        <div v-if="loading" class="flex items-center justify-center py-16">
          <svg class="h-6 w-6 animate-spin text-blue-500" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path d="M4 12a8 8 0 018-8v4l3-3-3-3v4a8 8 0 100 16 8 8 0 008-8h-4"/></svg>
          <span class="ml-3 text-sm text-slate-500">分析文档命名...</span>
        </div>

        <template v-else>
          <!-- Already has archive numbers -->
          <div v-if="allHaveArchive" class="px-6 py-5 space-y-4 overflow-y-auto flex-1 min-h-0">
            <div class="rounded-lg border border-green-200 bg-green-50 px-4 py-3">
              <div class="flex items-center gap-2 text-sm font-medium text-green-700">
                <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
                所有文档已包含有效档号
              </div>
              <p class="mt-1 text-xs text-green-600">系统从文件名中识别出档号信息，确认后将自动生成五级目录树。</p>
            </div>
            <div class="rounded-lg border border-slate-200 overflow-hidden">
              <table class="w-full text-xs">
                <thead class="sticky top-0 bg-slate-50">
                  <tr class="border-b border-slate-200">
                    <th class="px-3 py-2 text-left font-semibold text-slate-500 w-10">#</th>
                    <th class="px-3 py-2 text-left font-semibold text-slate-500">档号</th>
                    <th class="px-3 py-2 text-left font-semibold text-slate-500">存放路径</th>
                    <th class="px-3 py-2 text-left font-semibold text-slate-500 w-12">页数</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100">
                  <tr v-for="(doc, i) in docs" :key="doc.doc_id" class="hover:bg-slate-50/50">
                    <td class="px-3 py-1.5 tabular-nums text-slate-400">{{ i + 1 }}</td>
                    <td class="px-3 py-1.5 font-mono text-slate-700">{{ doc.archive_no }}</td>
                    <td class="px-3 py-1.5 font-mono text-slate-400">{{ doc.storage_path }}</td>
                    <td class="px-3 py-1.5 tabular-nums text-slate-400">{{ doc.page_count }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <!-- Per-doc naming -->
          <div v-else class="flex flex-col flex-1 min-h-0 overflow-hidden">
            <!-- Naming rule banner -->
            <div class="px-6 pt-4 pb-3 flex-shrink-0 space-y-3">
              <div class="flex items-center gap-3 text-xs">
                <div class="flex items-center gap-1 text-blue-600 font-mono">
                  <span class="rounded bg-blue-50 border border-blue-200 px-1.5 py-0.5">全宗</span>
                  <span class="text-blue-300">·</span>
                  <span class="rounded bg-blue-50 border border-blue-200 px-1.5 py-0.5">年度</span>
                  <span class="text-blue-300">·</span>
                  <span class="rounded bg-blue-50 border border-blue-200 px-1.5 py-0.5">期限</span>
                  <span class="text-blue-300">-</span>
                  <span class="rounded bg-blue-50 border border-blue-200 px-1.5 py-0.5">件号</span>
                </div>
                <span class="text-slate-300">|</span>
                <span class="text-slate-400">{{ needsNamingCount }} 个文档待命名</span>
                <span v-if="namedCount > 0" class="text-green-600">· {{ namedCount }} 个已有档号</span>
              </div>

              <!-- Batch fill toolbar -->
              <div class="flex items-end gap-2 rounded-lg border border-slate-200 bg-slate-50/80 px-3 py-2.5">
                <span class="text-[10px] font-semibold text-slate-400 uppercase tracking-wider pb-1.5 flex-shrink-0">批量填充</span>
                <div class="flex-1 grid grid-cols-3 gap-2">
                  <select v-model="batchFill.fonds_code"
                    class="rounded border border-slate-200 bg-white px-2 py-1 text-[11px] font-mono focus:border-blue-400 focus:outline-none transition-colors">
                    <option value="">全宗代码</option>
                    <option v-for="f in FONDS_OPTIONS" :key="f.value" :value="f.value">{{ f.label }}</option>
                  </select>
                  <input v-model="batchFill.year" type="text" placeholder="年度" maxlength="4"
                    class="rounded border border-slate-200 bg-white px-2 py-1 text-[11px] font-mono focus:border-blue-400 focus:outline-none transition-colors" />
                  <select v-model="batchFill.retention_code"
                    class="rounded border border-slate-200 bg-white px-2 py-1 text-[11px] focus:border-blue-400 focus:outline-none transition-colors">
                    <option value="">期限</option>
                    <option value="D10">D10 永久</option>
                    <option value="D30">D30 30年</option>
                    <option value="D10Y">D10Y 10年</option>
                  </select>
                </div>
                <button @click="applyBatchFill"
                  class="flex-shrink-0 rounded-md bg-blue-600 px-3 py-1 text-[11px] font-semibold text-white hover:bg-blue-700 transition-colors disabled:opacity-40"
                  :disabled="!batchFill.fonds_code && !batchFill.year && !batchFill.retention_code">
                  应用到所有未命名
                </button>
              </div>
            </div>

            <!-- Doc editing table (scrollable) -->
            <div class="flex-1 min-h-0 overflow-y-auto px-6 pb-3">
              <div class="rounded-lg border border-slate-200 overflow-hidden">
                <table class="w-full text-[11px]">
                  <thead class="sticky top-0 bg-slate-50 z-10">
                    <tr class="border-b border-slate-200">
                      <th class="px-2 py-2 text-left font-semibold text-slate-500 w-8">#</th>
                      <th class="px-2 py-2 text-left font-semibold text-slate-500 min-w-[120px]">文档名称</th>
                      <th class="px-2 py-2 text-left font-semibold text-slate-500 w-24">全宗代码</th>
                      <th class="px-2 py-2 text-left font-semibold text-slate-500 w-20">年度</th>
                      <th class="px-2 py-2 text-left font-semibold text-slate-500 w-24">保管期限</th>
                      <th class="px-2 py-2 text-left font-semibold text-slate-500 min-w-[140px]">预览档号</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-slate-50">
                    <tr v-for="(doc, i) in docRows" :key="doc.doc_id"
                      :class="doc.needs_naming ? 'bg-white' : 'bg-green-50/30'">
                      <td class="px-2 py-1.5 tabular-nums text-slate-400">{{ i + 1 }}</td>
                      <td class="px-2 py-1.5 text-slate-600 truncate max-w-[160px]" :title="doc.title || '未命名'">
                        {{ doc.title || '未命名' }}
                        <span class="text-slate-300 text-[10px]">{{ doc.page_count }}页</span>
                        <span v-if="doc._has_ai" class="ml-1 inline-flex items-center rounded bg-purple-100 px-1 py-0 text-[9px] font-semibold text-purple-600 cursor-help" :title="'AI推荐: ' + (doc._ai_reason || '基于文档内容分析')">AI</span>
                      </td>
                      <!-- Editable fields for unnamed docs -->
                      <template v-if="doc.needs_naming">
                        <td class="px-1 py-1">
                          <select v-model="doc._fonds"
                            class="w-full rounded border border-slate-200 bg-white px-1.5 py-1 text-[11px] font-mono focus:border-blue-400 focus:outline-none transition-colors">
                            <option value="">-</option>
                            <option v-for="f in FONDS_OPTIONS" :key="f.value" :value="f.value">{{ f.label }}</option>
                          </select>
                        </td>
                        <td class="px-1 py-1">
                          <input v-model="doc._year" type="text" placeholder="2024" maxlength="4"
                            class="w-full rounded border border-slate-200 bg-white px-1.5 py-1 text-[11px] font-mono focus:border-blue-400 focus:outline-none transition-colors" />
                        </td>
                        <td class="px-1 py-1">
                          <select v-model="doc._retention"
                            class="w-full rounded border border-slate-200 bg-white px-1 py-1 text-[11px] focus:border-blue-400 focus:outline-none transition-colors">
                            <option value="">-</option>
                            <option value="D10">D10</option>
                            <option value="D30">D30</option>
                            <option value="D10Y">D10Y</option>
                          </select>
                        </td>
                      </template>
                      <!-- Read-only for already-named docs -->
                      <template v-else>
                        <td class="px-2 py-1.5 font-mono text-green-600" colspan="3">
                          <svg class="inline h-3 w-3 mr-1 text-green-500" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5"/></svg>
                          {{ doc.archive_no }}
                        </td>
                      </template>
                      <td class="px-2 py-1.5 font-mono text-[10px]" :class="doc.needs_naming ? (previewArchiveNo(doc) ? 'text-blue-600' : 'text-slate-300') : 'text-slate-400'">
                        {{ previewArchiveNo(doc) || doc.archive_no || '-' }}
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          <!-- Footer -->
          <div class="flex items-center justify-between border-t border-[var(--gov-border)] px-6 py-3 bg-slate-50/50 flex-shrink-0">
            <p v-if="applyError" class="text-xs text-red-600 max-w-[50%] truncate">{{ applyError }}</p>
            <div v-else class="text-[10px] text-slate-400">
              <template v-if="!allHaveArchive && validDocCount > 0">
                {{ validDocCount }}/{{ needsNamingCount }} 个文档配置有效
              </template>
            </div>
            <div class="flex items-center gap-2">
              <button
                class="rounded-lg border border-slate-200 px-4 py-2 text-sm text-slate-600 hover:bg-slate-100 transition-colors"
                @click="$emit('update:modelValue', false)"
              >取消</button>
              <button
                v-if="allHaveArchive"
                :disabled="applying"
                class="rounded-lg bg-green-600 px-4 py-2 text-sm font-semibold text-white hover:bg-green-700 disabled:opacity-50 transition-colors"
                @click="handleConfirm"
              >
                {{ applying ? '处理中...' : '确认并生成目录树' }}
              </button>
              <button
                v-else
                :disabled="applying || validDocCount === 0"
                class="rounded-lg bg-[var(--gov-primary)] px-4 py-2 text-sm font-semibold text-white hover:bg-[var(--gov-primary-hover)] disabled:opacity-50 transition-colors"
                @click="handleApply"
              >
                {{ applying ? '分配中...' : `分配 ${validDocCount} 个档号` }}
              </button>
            </div>
          </div>
        </template>
      </div>
    </div>
  </transition>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { suggestArchiveNaming, applyArchiveNaming } from '@/api/archive'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  batchId: { type: String, required: true },
})
const emit = defineEmits(['update:modelValue', 'applied'])

const loading = ref(false)
const allHaveArchive = ref(false)
const docs = ref([])
const applying = ref(false)
const applyError = ref('')

const FONDS_OPTIONS = [
  { value: 'WS', label: 'WS 文书' },
  { value: 'KJ', label: 'KJ 科技' },
  { value: 'RS', label: 'RS 人事' },
  { value: 'CW', label: 'CW 财务' },
  { value: 'JJ', label: 'JJ 基建' },
  { value: 'SB', label: 'SB 设备' },
  { value: 'HB', label: 'HB 会标' },
  { value: 'ZP', label: 'ZP 照片' },
]

const batchFill = ref({ fonds_code: '', year: String(new Date().getFullYear()), retention_code: '' })

// docs with per-row editable fields
const docRows = computed(() => docs.value)
const needsNamingCount = computed(() => docs.value.filter(d => d.needs_naming).length)
const namedCount = computed(() => docs.value.filter(d => !d.needs_naming).length)

function isRowValid(doc) {
  if (!doc.needs_naming) return false
  return doc._fonds && /^[A-Za-z]{1,10}$/.test(doc._fonds) && /^\d{4}$/.test(doc._year) && doc._retention
}

const validDocCount = computed(() => docs.value.filter(isRowValid).length)

function previewArchiveNo(doc) {
  if (!doc.needs_naming || !isRowValid(doc)) return ''
  // Count position: among docs with same (fonds, year, retention), what index is this one?
  const key = `${doc._fonds}|${doc._year}|${doc._retention}`
  let idx = 0
  for (const d of docs.value) {
    if (!d.needs_naming || !isRowValid(d)) continue
    const dk = `${d._fonds}|${d._year}|${d._retention}`
    if (dk === key) {
      idx++
      if (d === doc) break
    }
  }
  return `${doc._fonds.toUpperCase()}·${doc._year}·${doc._retention}-${String(idx).padStart(4, '0')}`
}

function applyBatchFill() {
  for (const doc of docs.value) {
    if (!doc.needs_naming) continue
    if (batchFill.value.fonds_code) doc._fonds = batchFill.value.fonds_code.toUpperCase()
    if (batchFill.value.year) doc._year = batchFill.value.year
    if (batchFill.value.retention_code) doc._retention = batchFill.value.retention_code
  }
}

watch(() => props.modelValue, async (open) => {
  if (open) {
    await loadSuggestion()
  }
})

async function loadSuggestion() {
  loading.value = true
  applyError.value = ''
  try {
    const { data } = await suggestArchiveNaming(props.batchId)
    allHaveArchive.value = data.has_archive_no

    // Attach per-row editable fields; pre-fill from AI suggestion if available
    docs.value = (data.docs || []).map(d => {
      const ai = d.ai_suggestion
      return {
        ...d,
        _fonds: ai?.fonds_code || '',
        _year: ai?.year || String(new Date().getFullYear()),
        _retention: ai?.retention_code || '',
        _ai_reason: ai?.reason || '',
        _has_ai: Boolean(ai?.fonds_code),
      }
    })

    // Pre-fill batch toolbar from parsed example or first AI suggestion
    const firstAi = (data.docs || []).find(d => d.ai_suggestion?.fonds_code)?.ai_suggestion
    if (data.parsed?.fonds_code || data.parsed?.year || data.parsed?.retention_code) {
      batchFill.value.fonds_code = data.parsed.fonds_code || ''
      batchFill.value.year = data.parsed.year || String(new Date().getFullYear())
      batchFill.value.retention_code = data.parsed.retention_code || ''
      applyBatchFill()
    } else if (firstAi) {
      batchFill.value.fonds_code = firstAi.fonds_code || ''
      batchFill.value.year = firstAi.year || String(new Date().getFullYear())
      batchFill.value.retention_code = firstAi.retention_code || ''
    }
  } catch (e) {
    applyError.value = '加载失败：' + (e?.response?.data?.detail || e.message || '未知错误')
  } finally {
    loading.value = false
  }
}

async function handleConfirm() {
  applying.value = true
  applyError.value = ''
  try {
    emit('applied', { mode: 'existing', docs: docs.value })
    emit('update:modelValue', false)
  } finally {
    applying.value = false
  }
}

async function handleApply() {
  applying.value = true
  applyError.value = ''
  try {
    // Build per-doc config array
    const docConfigs = docs.value
      .filter(d => d.needs_naming && isRowValid(d))
      .map(d => ({
        doc_id: d.doc_id,
        fonds_code: d._fonds.toUpperCase(),
        year: d._year,
        retention_code: d._retention,
      }))
    if (!docConfigs.length) {
      applyError.value = '没有有效的文档配置'
      return
    }
    const { data } = await applyArchiveNaming(props.batchId, { docs: docConfigs })
    emit('applied', { mode: 'assigned', ...data })
    emit('update:modelValue', false)
  } catch (e) {
    applyError.value = '分配失败：' + (e?.response?.data?.detail || e.message || '未知错误')
  } finally {
    applying.value = false
  }
}
</script>
