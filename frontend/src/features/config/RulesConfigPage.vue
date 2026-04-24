<template>
  <AppShell>
    <div class="rc-page">
      <!-- Header -->
      <div class="rc-header">
        <div>
          <h1 class="rc-title">规则配置</h1>
          <p class="rc-subtitle">管理 OCR 识别规则与策略快照，控制文档处理流程行为。</p>
        </div>
        <div class="rc-header-actions">
          <button v-if="canEdit" @click="openCreateForm" class="rc-btn rc-btn--primary">
            <svg class="rc-btn-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15"/></svg>
            新建快照
          </button>
          <button @click="loadSnapshots" class="rc-btn rc-btn--ghost" :disabled="loading">
            <svg :class="['rc-btn-icon', loading && 'animate-spin']" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M16.023 9.348h4.992v-.001M2.985 19.644v-4.992m0 0h4.992m-4.993 0l3.181 3.183a8.25 8.25 0 0013.803-3.7M4.031 9.865a8.25 8.25 0 0113.803-3.7l3.181 3.182m0-4.991v4.99"/></svg>
          </button>
        </div>
      </div>

      <!-- Toast -->
      <Transition name="rc-toast">
        <div v-if="opMsg" class="rc-toast" :class="opMsg.ok ? 'rc-toast--ok' : 'rc-toast--err'" @click="opMsg = null">
          <svg v-if="opMsg.ok" class="rc-toast-icon" viewBox="0 0 20 20" fill="currentColor"><path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.857-9.809a.75.75 0 00-1.214-.882l-3.483 4.79-1.88-1.88a.75.75 0 10-1.06 1.061l2.5 2.5a.75.75 0 001.137-.089l4-5.5z" clip-rule="evenodd"/></svg>
          <svg v-else class="rc-toast-icon" viewBox="0 0 20 20" fill="currentColor"><path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.28 7.22a.75.75 0 00-1.06 1.06L8.94 10l-1.72 1.72a.75.75 0 101.06 1.06L10 11.06l1.72 1.72a.75.75 0 101.06-1.06L11.06 10l1.72-1.72a.75.75 0 00-1.06-1.06L10 8.94 8.28 7.22z" clip-rule="evenodd"/></svg>
          {{ opMsg.text }}
        </div>
      </Transition>

      <!-- Body -->
      <div class="rc-body">
        <!-- Left: Snapshot list -->
        <aside class="rc-sidebar">
          <div class="rc-sidebar-head">
            <span class="rc-sidebar-label">策略快照</span>
            <span class="rc-sidebar-count">{{ snapshots.length }}</span>
          </div>

          <div v-if="loading && !snapshots.length" class="rc-sidebar-empty">
            <div class="rc-skeleton rc-skeleton--card"></div>
            <div class="rc-skeleton rc-skeleton--card"></div>
          </div>

          <div v-else-if="!snapshots.length" class="rc-sidebar-empty">
            <div class="rc-empty-illust">
              <svg class="rc-empty-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.2">
                <path stroke-linecap="round" stroke-linejoin="round" d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m0 12.75h7.5m-7.5 3H12M10.5 2.25H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z"/>
              </svg>
            </div>
            <p class="rc-empty-text">暂无策略快照</p>
            <p class="rc-empty-hint">点击「新建快照」开始配置规则</p>
          </div>

          <div v-else class="rc-snapshot-list">
            <button
              v-for="s in snapshots"
              :key="s.id"
              @click="selectSnapshot(s)"
              class="rc-snapshot-item"
              :class="{ 'rc-snapshot-item--active': selected?.id === s.id }"
            >
              <div class="rc-snapshot-dot" :class="selected?.id === s.id ? 'rc-snapshot-dot--active' : ''"></div>
              <div class="rc-snapshot-info">
                <span class="rc-snapshot-ver">{{ s.version || s.id }}</span>
                <span class="rc-snapshot-time">{{ fmt(s.created_at) }}</span>
              </div>
              <div v-if="selected?.id === s.id" class="rc-snapshot-check">
                <svg class="h-3.5 w-3.5" viewBox="0 0 20 20" fill="currentColor"><path fill-rule="evenodd" d="M16.704 4.153a.75.75 0 01.143 1.052l-8 10.5a.75.75 0 01-1.127.075l-4.5-4.5a.75.75 0 011.06-1.06l3.894 3.893 7.48-9.817a.75.75 0 011.05-.143z" clip-rule="evenodd"/></svg>
              </div>
            </button>
          </div>
        </aside>

        <!-- Right: Detail / Editor -->
        <main class="rc-main">
          <!-- EDITING MODE -->
          <div v-if="editing" class="rc-editor">
            <div class="rc-editor-head">
              <div class="rc-editor-title-row">
                <div class="rc-editor-badge" :class="editingNew ? 'rc-editor-badge--new' : 'rc-editor-badge--edit'">
                  {{ editingNew ? '新建' : '编辑' }}
                </div>
                <h2 class="rc-editor-title">{{ editingNew ? '新建策略快照' : `编辑 ${selected?.version || ''}` }}</h2>
              </div>
              <div class="rc-editor-actions">
                <button @click="cancelEdit" class="rc-btn rc-btn--ghost">取消</button>
                <button @click="saveEdit" :disabled="saving" class="rc-btn rc-btn--primary">
                  <svg v-if="saving" class="rc-btn-icon animate-spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M16.023 9.348h4.992v-.001M2.985 19.644v-4.992m0 0h4.992m-4.993 0l3.181 3.183a8.25 8.25 0 0013.803-3.7M4.031 9.865a8.25 8.25 0 0113.803-3.7l3.181 3.182m0-4.991v4.99"/></svg>
                  {{ saving ? '保存中...' : '保存快照' }}
                </button>
              </div>
            </div>

            <!-- Version input for new -->
            <div v-if="editingNew" class="rc-version-field">
              <label class="rc-field-label">版本号</label>
              <input v-model="editForm.version" class="rc-input" placeholder="如 v1.0, v2024.04" />
            </div>

            <!-- Rule cards -->
            <div class="rc-rule-grid">
              <div v-for="rule in ruleDefinitions" :key="rule.key" class="rc-rule-card">
                <div class="rc-rule-card-head">
                  <div class="rc-rule-icon" :style="{ background: rule.bgColor }">
                    <svg class="h-4 w-4" :style="{ color: rule.color }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
                      <path stroke-linecap="round" stroke-linejoin="round" :d="rule.icon"/>
                    </svg>
                  </div>
                  <div>
                    <p class="rc-rule-name">{{ rule.label }}</p>
                    <p class="rc-rule-desc">{{ rule.desc }}</p>
                  </div>
                </div>
                <textarea
                  v-model="editForm[rule.key]"
                  :rows="rule.rows || 3"
                  class="rc-textarea"
                  :placeholder="rule.placeholder"
                ></textarea>
              </div>
            </div>
          </div>

          <!-- VIEW MODE -->
          <div v-else-if="selectedDetail" class="rc-detail">
            <div class="rc-detail-head">
              <div>
                <div class="rc-detail-ver">
                  <span class="rc-ver-badge">{{ selectedDetail.version || selectedDetail.id }}</span>
                  <span v-if="selectedDetail.created_by" class="rc-detail-by">由 {{ selectedDetail.created_by }} 创建</span>
                </div>
                <p class="rc-detail-time">{{ fmt(selectedDetail.created_at) }}</p>
              </div>
              <div class="rc-detail-actions">
                <button v-if="canEdit" @click="duplicateSnapshot" class="rc-btn rc-btn--ghost" title="复制为新快照">
                  <svg class="rc-btn-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path stroke-linecap="round" stroke-linejoin="round" d="M15.75 17.25v3.375c0 .621-.504 1.125-1.125 1.125h-9.75a1.125 1.125 0 01-1.125-1.125V7.875c0-.621.504-1.125 1.125-1.125H6.75a9.06 9.06 0 011.5.124m7.5 10.376h3.375c.621 0 1.125-.504 1.125-1.125V11.25c0-4.46-3.243-8.161-7.5-8.876a9.06 9.06 0 00-1.5-.124H9.375c-.621 0-1.125.504-1.125 1.125v3.5m7.5 10.375H9.375a1.125 1.125 0 01-1.125-1.125v-9.25m0 0a2.625 2.625 0 115.25 0"/></svg>
                  复制
                </button>
                <button v-if="canEdit" @click="openEditForm" class="rc-btn rc-btn--primary">
                  <svg class="rc-btn-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M16.862 4.487l1.687-1.688a1.875 1.875 0 112.652 2.652L10.582 16.07a4.5 4.5 0 01-1.897 1.13L6 18l.8-2.685a4.5 4.5 0 011.13-1.897l8.932-8.931zm0 0L19.5 7.125M18 14v4.75A2.25 2.25 0 0115.75 21H5.25A2.25 2.25 0 013 18.75V8.25A2.25 2.25 0 015.25 6H10"/></svg>
                  编辑
                </button>
              </div>
            </div>

            <!-- Rule cards view -->
            <div class="rc-rule-grid">
              <div v-for="rule in ruleDefinitions" :key="rule.key" class="rc-view-card">
                <div class="rc-view-card-head">
                  <div class="rc-rule-icon rc-rule-icon--sm" :style="{ background: rule.bgColor }">
                    <svg class="h-3.5 w-3.5" :style="{ color: rule.color }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
                      <path stroke-linecap="round" stroke-linejoin="round" :d="rule.icon"/>
                    </svg>
                  </div>
                  <span class="rc-view-card-label">{{ rule.label }}</span>
                  <span class="rc-view-card-status" :class="hasRuleValue(rule.key) ? 'rc-view-card-status--on' : 'rc-view-card-status--off'">
                    {{ hasRuleValue(rule.key) ? '已配置' : '未配置' }}
                  </span>
                </div>
                <pre v-if="hasRuleValue(rule.key)" class="rc-view-code">{{ formatRuleValue(rule.key) }}</pre>
                <p v-else class="rc-view-empty">{{ rule.placeholder }}</p>
              </div>
            </div>

            <!-- Raw JSON toggle -->
            <div class="rc-raw-toggle">
              <button @click="showRawJson = !showRawJson" class="rc-raw-btn">
                <svg class="rc-btn-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path stroke-linecap="round" stroke-linejoin="round" d="M17.25 6.75L22.5 12l-5.25 5.25m-10.5 0L1.5 12l5.25-5.25m7.5-3l-4.5 16.5"/></svg>
                {{ showRawJson ? '收起' : '查看原始 JSON' }}
              </button>
              <Transition name="rc-expand">
                <pre v-if="showRawJson" class="rc-raw-json">{{ prettyRules }}</pre>
              </Transition>
            </div>
          </div>

          <!-- EMPTY STATE -->
          <div v-else class="rc-main-empty">
            <div class="rc-main-empty-illust">
              <svg class="rc-main-empty-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1">
                <path stroke-linecap="round" stroke-linejoin="round" d="M9.594 3.94c.09-.542.56-.94 1.11-.94h2.593c.55 0 1.02.398 1.11.94l.213 1.281c.063.374.313.686.645.87.074.04.147.083.22.127.324.196.72.257 1.075.124l1.217-.456a1.125 1.125 0 011.37.49l1.296 2.247a1.125 1.125 0 01-.26 1.431l-1.003.827c-.293.24-.438.613-.431.992a6.759 6.759 0 010 .255c-.007.378.138.75.43.99l1.005.828c.424.35.534.954.26 1.43l-1.298 2.247a1.125 1.125 0 01-1.369.491l-1.217-.456c-.355-.133-.75-.072-1.076.124a6.57 6.57 0 01-.22.128c-.331.183-.581.495-.644.869l-.213 1.28c-.09.543-.56.941-1.11.941h-2.594c-.55 0-1.02-.398-1.11-.94l-.213-1.281c-.062-.374-.312-.686-.644-.87a6.52 6.52 0 01-.22-.127c-.325-.196-.72-.257-1.076-.124l-1.217.456a1.125 1.125 0 01-1.369-.49l-1.297-2.247a1.125 1.125 0 01.26-1.431l1.004-.827c.292-.24.437-.613.43-.992a6.932 6.932 0 010-.255c.007-.378-.138-.75-.43-.99l-1.004-.828a1.125 1.125 0 01-.26-1.43l1.297-2.247a1.125 1.125 0 011.37-.491l1.216.456c.356.133.751.072 1.076-.124.072-.044.146-.087.22-.128.332-.183.582-.495.644-.869l.214-1.281z"/>
                <path stroke-linecap="round" stroke-linejoin="round" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"/>
              </svg>
            </div>
            <p class="rc-main-empty-title">选择或新建快照</p>
            <p class="rc-main-empty-desc">从左侧选择策略快照查看详情，或创建新快照开始配置规则。</p>
          </div>
        </main>
      </div>
    </div>
  </AppShell>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { formatDateTime } from '@/utils/datetime'

import AppShell from '@/layouts/AppShell.vue'
import { useAuthState } from '@/composables/useAuthState'
import { listPolicySnapshots, getPolicySnapshot, createPolicySnapshot, updatePolicySnapshot } from '@/api/archive'

const { authProfile } = useAuthState()

const loading = ref(false)
const saving = ref(false)
const snapshots = ref([])
const selected = ref(null)
const selectedDetail = ref(null)
const editing = ref(false)
const editingNew = ref(false)
const opMsg = ref(null)
const showRawJson = ref(false)
const canEdit = computed(() => authProfile.value.isSysAdmin)

// Rule definitions with icons, colors, descriptions
const ruleDefinitions = [
  {
    key: 'split_rules', label: '分件规则', desc: '控制如何将扫描页面拆分为独立档案件',
    icon: 'M7.5 21L3 16.5m0 0L7.5 12M3 16.5h13.5m0-13.5L21 7.5m0 0L16.5 12M21 7.5H7.5',
    color: '#3b82f6', bgColor: 'rgba(59,130,246,0.1)', rows: 4,
    placeholder: 'JSON 数组，如 [{"type":"boundary","pattern":"第.*卷"}]',
  },
  {
    key: 'sort_rules', label: '排序规则', desc: '件内文档的排列逻辑',
    icon: 'M3 7.5L7.5 3m0 0L12 7.5M7.5 3v13.5m13.5 0L16.5 21m0 0L12 16.5m4.5 4.5V7.5',
    color: '#8b5cf6', bgColor: 'rgba(139,92,246,0.1)', rows: 3,
    placeholder: '如 {"primary":"date","secondary":"doc_no"}',
  },
  {
    key: 'numbering_rules', label: '编号规则', desc: '自动编号格式和起始值',
    icon: 'M5.25 8.25h15m-16.5 7.5h15m-1.8-13.5l-3.9 19.5m-2.1-19.5l-3.9 19.5',
    color: '#06b6d4', bgColor: 'rgba(6,182,212,0.1)', rows: 3,
    placeholder: '如 {"prefix":"A-","start":1,"padding":3}',
  },
  {
    key: 'retention_rules', label: '保管期限', desc: '根据条件自动设置档案保管期限',
    icon: 'M12 6v6h4.5m4.5 0a9 9 0 11-18 0 9 9 0 0118 0z',
    color: '#f59e0b', bgColor: 'rgba(245,158,11,0.1)', rows: 3,
    placeholder: '如 [{"match":"密级","period":"永久"}]',
  },
  {
    key: 'field_rules', label: '字段提取', desc: 'OCR 后如何提取标题、文号等字段',
    icon: 'M3.375 19.5h17.25m-17.25 0a1.125 1.125 0 01-1.125-1.125M3.375 19.5h7.5c.621 0 1.125-.504 1.125-1.125m-9.75 0V5.625m0 12.75v-1.5c0-.621.504-1.125 1.125-1.125m18.375 2.625V5.625m0 12.75c0 .621-.504 1.125-1.125 1.125m1.125-1.125v-1.5c0-.621-.504-1.125-1.125-1.125m0 3.75h-7.5A1.125 1.125 0 0112 18.375m9.75-12.75c0-.621-.504-1.125-1.125-1.125H3.375c-.621 0-1.125.504-1.125 1.125m19.5 0v1.5c0 .621-.504 1.125-1.125 1.125M2.25 5.625v1.5c0 .621.504 1.125 1.125 1.125m0 0h17.25m-17.25 0h7.5c.621 0 1.125.504 1.125 1.125M3.375 8.25c-.621 0-1.125.504-1.125 1.125v1.5c0 .621.504 1.125 1.125 1.125m17.25-3.75h-7.5c-.621 0-1.125.504-1.125 1.125m8.625-1.125c.621 0 1.125.504 1.125 1.125v1.5c0 .621-.504 1.125-1.125 1.125m-17.25 0h7.5m-7.5 0c-.621 0-1.125.504-1.125 1.125v1.5c0 .621.504 1.125 1.125 1.125M12 10.875v-1.5m0 1.5c0 .621-.504 1.125-1.125 1.125M12 10.875c0 .621.504 1.125 1.125 1.125m-2.25 0c.621 0 1.125.504 1.125 1.125M13.125 12h7.5m-7.5 0c-.621 0-1.125.504-1.125 1.125M20.625 12c.621 0 1.125.504 1.125 1.125v1.5c0 .621-.504 1.125-1.125 1.125m-17.25 0h7.5M12 14.625v-1.5m0 1.5c0 .621-.504 1.125-1.125 1.125M12 14.625c0 .621.504 1.125 1.125 1.125m-2.25 0c.621 0 1.125.504 1.125 1.125m0 0v.375',
    color: '#10b981', bgColor: 'rgba(16,185,129,0.1)', rows: 3,
    placeholder: '如 {"title":"llm","doc_no":"regex","date":"llm"}',
  },
  {
    key: 'tag_rules', label: '标签规则', desc: '文档分类标签与文种定义',
    icon: 'M9.568 3H5.25A2.25 2.25 0 003 5.25v4.318c0 .597.237 1.17.659 1.591l9.581 9.581c.699.699 1.78.872 2.607.33a18.095 18.095 0 005.223-5.223c.542-.827.369-1.908-.33-2.607L11.16 3.66A2.25 2.25 0 009.568 3z M6 6h.008v.008H6V6z',
    color: '#ec4899', bgColor: 'rgba(236,72,153,0.1)', rows: 3,
    placeholder: '如 [{"category":"文种","values":["通知","报告","请示"]}]',
  },
  {
    key: 'review_thresholds', label: '审核阈值', desc: '置信度低于阈值时自动触发人工审核',
    icon: 'M9 12.75L11.25 15 15 9.75m-3-7.036A11.959 11.959 0 013.598 6 11.99 11.99 0 003 9.749c0 5.592 3.824 10.29 9 11.623 5.176-1.332 9-6.03 9-11.622 0-1.31-.21-2.571-.598-3.751h-.152c-3.196 0-6.1-1.248-8.25-3.285z',
    color: '#ef4444', bgColor: 'rgba(239,68,68,0.1)', rows: 3,
    placeholder: '如 {"boundary_confidence":0.7,"metadata_confidence":0.6}',
  },
]

function createEmptyEditForm(version = '') {
  const form = { version }
  ruleDefinitions.forEach(r => { form[r.key] = '' })
  return form
}

const editForm = ref(createEmptyEditForm())

function fmt(v) { return formatDateTime(v) }

function extractRules(detail) {
  const rules = detail?.rules_json || detail?.rules
  return rules && typeof rules === 'object' ? rules : {}
}

function normalizeSnapshotDetail(detail = {}) {
  const rules = extractRules(detail)
  return { ...detail, rules, rules_json: rules }
}

function extractArray(data, keys = ['items']) {
  for (const key of keys) {
    if (Array.isArray(data?.[key])) return data[key]
  }
  if (Array.isArray(data)) return data
  return []
}

const prettyRules = computed(() => {
  if (!selectedDetail.value) return '{}'
  return JSON.stringify(extractRules(selectedDetail.value), null, 2)
})

function hasRuleValue(key) {
  if (!selectedDetail.value) return false
  const rules = extractRules(selectedDetail.value)
  const v = rules[key]
  if (v == null) return false
  if (typeof v === 'string') return v.trim().length > 0
  if (Array.isArray(v)) return v.length > 0
  if (typeof v === 'object') return Object.keys(v).length > 0
  return true
}

function formatRuleValue(key) {
  const rules = extractRules(selectedDetail.value)
  const v = rules[key]
  if (typeof v === 'string') return v
  return JSON.stringify(v, null, 2)
}

async function loadSnapshots() {
  loading.value = true
  try {
    const currentSelectedId = selected.value?.id
    const res = await listPolicySnapshots()
    snapshots.value = extractArray(res.data)
    const nextSelected = snapshots.value.find((item) => item.id === currentSelectedId) || snapshots.value[0]
    if (nextSelected) {
      await selectSnapshot(nextSelected)
    } else {
      selected.value = null
      selectedDetail.value = null
    }
  } catch (e) {
    console.error('加载策略快照失败', e)
    snapshots.value = []
  } finally {
    loading.value = false
  }
}

async function selectSnapshot(snapshot) {
  selected.value = snapshot
  selectedDetail.value = null
  editing.value = false
  showRawJson.value = false
  try {
    if (snapshot?.id) {
      const res = await getPolicySnapshot(snapshot.id)
      selectedDetail.value = normalizeSnapshotDetail(res.data || snapshot)
    } else {
      selectedDetail.value = normalizeSnapshotDetail(snapshot)
    }
  } catch (e) {
    console.error('加载策略详情失败', e)
    selectedDetail.value = normalizeSnapshotDetail(snapshot)
  }
}

function openCreateForm() {
  if (!canEdit.value) return
  editing.value = true
  editingNew.value = true
  editForm.value = createEmptyEditForm()
}

function openEditForm() {
  if (!canEdit.value || !selectedDetail.value) return
  editing.value = true
  editingNew.value = false
  const rules = extractRules(selectedDetail.value)
  editForm.value = {
    version: selectedDetail.value.version || '',
    ...Object.fromEntries(ruleDefinitions.map(r => [r.key, safeStr(rules[r.key])])),
  }
}

function duplicateSnapshot() {
  if (!canEdit.value || !selectedDetail.value) return
  editing.value = true
  editingNew.value = true
  const rules = extractRules(selectedDetail.value)
  editForm.value = {
    version: `${selectedDetail.value.version || 'v1'}-copy`,
    ...Object.fromEntries(ruleDefinitions.map(r => [r.key, safeStr(rules[r.key])])),
  }
}

function cancelEdit() {
  editing.value = false
  editingNew.value = false
}

function safeStr(v) {
  if (v == null) return ''
  if (typeof v === 'string') return v
  return JSON.stringify(v, null, 2)
}

function safeParse(v) {
  if (!v || !v.trim()) return null
  try { return JSON.parse(v) } catch { return v }
}

function buildRulesPayload() {
  const entries = ruleDefinitions.map(r => [r.key, safeParse(editForm.value[r.key])])
  return Object.fromEntries(entries.filter(([, value]) => value !== null && value !== undefined))
}

async function saveEdit() {
  if (!canEdit.value) {
    opMsg.value = { ok: false, text: '当前账号仅可查看规则，不能修改快照。' }
    return
  }
  saving.value = true
  opMsg.value = null
  try {
    const payload = {
      version_tag: editForm.value.version || undefined,
      rules_json: buildRulesPayload(),
    }
    if (editingNew.value) {
      await createPolicySnapshot(payload)
      opMsg.value = { ok: true, text: '策略快照已创建' }
    } else {
      await updatePolicySnapshot(selected.value.id, payload)
      opMsg.value = { ok: true, text: '规则已更新' }
    }
    editing.value = false
    editingNew.value = false
    await loadSnapshots()
    setTimeout(() => { opMsg.value = null }, 3000)
  } catch (e) {
    opMsg.value = { ok: false, text: '保存失败：' + (e?.response?.data?.detail || e.message || '未知错误') }
  } finally {
    saving.value = false
  }
}

onMounted(loadSnapshots)
</script>

<style scoped>
/* ── Page layout ── */
.rc-page {
  display: flex;
  flex-direction: column;
  flex: 1;
  gap: 16px;
  padding: 24px;
  overflow: hidden;
  animation: rcSlideUp 0.35s ease-out;
}
@keyframes rcSlideUp {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

/* ── Header ── */
.rc-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}
.rc-title {
  font-size: 22px;
  font-weight: 800;
  color: #0f172a;
  letter-spacing: -0.01em;
}
.rc-subtitle {
  margin-top: 4px;
  font-size: 13px;
  color: #64748b;
}
.rc-header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

/* ── Buttons ── */
.rc-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 7px 14px;
  border-radius: 10px;
  font-size: 13px;
  font-weight: 600;
  border: none;
  cursor: pointer;
  transition: all 0.15s;
  white-space: nowrap;
}
.rc-btn:disabled { opacity: 0.5; cursor: default; }
.rc-btn--primary {
  background: linear-gradient(135deg, #3b82f6, #2563eb);
  color: #fff;
  box-shadow: 0 2px 8px rgba(37,99,235,0.25);
}
.rc-btn--primary:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 4px 14px rgba(37,99,235,0.35);
}
.rc-btn--ghost {
  background: #fff;
  color: #475569;
  border: 1px solid #e2e8f0;
}
.rc-btn--ghost:hover:not(:disabled) {
  background: #f8fafc;
  border-color: #cbd5e1;
}
.rc-btn-icon {
  width: 15px;
  height: 15px;
  flex-shrink: 0;
}

/* ── Toast ── */
.rc-toast {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 16px;
  border-radius: 10px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
}
.rc-toast--ok { background: #ecfdf5; border: 1px solid #a7f3d0; color: #065f46; }
.rc-toast--err { background: #fef2f2; border: 1px solid #fecaca; color: #991b1b; }
.rc-toast-icon { width: 18px; height: 18px; flex-shrink: 0; }
.rc-toast-enter-active, .rc-toast-leave-active { transition: all 0.3s ease; }
.rc-toast-enter-from, .rc-toast-leave-to { opacity: 0; transform: translateY(-8px); }

/* ── Body ── */
.rc-body {
  display: grid;
  grid-template-columns: 300px 1fr;
  gap: 16px;
  flex: 1;
  min-height: 0;
}
@media (max-width: 1023px) {
  .rc-body { grid-template-columns: 1fr; }
}

/* ── Sidebar ── */
.rc-sidebar {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 14px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.rc-sidebar-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.rc-sidebar-label {
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: #94a3b8;
}
.rc-sidebar-count {
  font-size: 10px;
  font-weight: 700;
  color: #64748b;
  background: #f1f5f9;
  border-radius: 6px;
  padding: 2px 7px;
}

/* ── Snapshot list ── */
.rc-snapshot-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.rc-snapshot-item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  text-align: left;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1.5px solid transparent;
  background: transparent;
  cursor: pointer;
  transition: all 0.15s;
}
.rc-snapshot-item:hover {
  background: #f8fafc;
}
.rc-snapshot-item--active {
  background: linear-gradient(135deg, rgba(59,130,246,0.06), rgba(139,92,246,0.04));
  border-color: rgba(59,130,246,0.25);
}
.rc-snapshot-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #cbd5e1;
  flex-shrink: 0;
  transition: all 0.2s;
}
.rc-snapshot-dot--active {
  background: #3b82f6;
  box-shadow: 0 0 0 3px rgba(59,130,246,0.2);
}
.rc-snapshot-info {
  flex: 1;
  min-width: 0;
}
.rc-snapshot-ver {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: #1e293b;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.rc-snapshot-time {
  display: block;
  font-size: 11px;
  color: #94a3b8;
  margin-top: 2px;
}
.rc-snapshot-check {
  color: #3b82f6;
  flex-shrink: 0;
}

/* ── Skeleton ── */
.rc-skeleton { border-radius: 10px; background: linear-gradient(90deg, #f1f5f9 25%, #e2e8f0 50%, #f1f5f9 75%); background-size: 200% 100%; animation: rcShimmer 1.5s infinite; }
.rc-skeleton--card { height: 56px; }
@keyframes rcShimmer { 0% { background-position: -200% 0; } 100% { background-position: 200% 0; } }

/* ── Sidebar empty ── */
.rc-sidebar-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 24px 8px;
}
.rc-empty-illust {
  width: 56px;
  height: 56px;
  border-radius: 16px;
  background: linear-gradient(135deg, #f1f5f9, #e2e8f0);
  display: flex;
  align-items: center;
  justify-content: center;
}
.rc-empty-icon { width: 28px; height: 28px; color: #94a3b8; }
.rc-empty-text { font-size: 13px; font-weight: 600; color: #64748b; }
.rc-empty-hint { font-size: 11px; color: #94a3b8; text-align: center; }

/* ── Main area ── */
.rc-main {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 20px;
  overflow-y: auto;
}

/* ── Editor ── */
.rc-editor { display: flex; flex-direction: column; gap: 18px; }
.rc-editor-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
}
.rc-editor-title-row { display: flex; align-items: center; gap: 10px; }
.rc-editor-badge {
  font-size: 10px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  padding: 3px 8px;
  border-radius: 6px;
}
.rc-editor-badge--new { background: #ecfdf5; color: #059669; }
.rc-editor-badge--edit { background: #eff6ff; color: #2563eb; }
.rc-editor-title { font-size: 16px; font-weight: 700; color: #0f172a; }
.rc-editor-actions { display: flex; gap: 8px; }

.rc-version-field { max-width: 320px; }
.rc-field-label {
  display: block;
  font-size: 12px;
  font-weight: 600;
  color: #64748b;
  margin-bottom: 6px;
}
.rc-input {
  width: 100%;
  padding: 8px 12px;
  border: 1.5px solid #e2e8f0;
  border-radius: 10px;
  font-size: 13px;
  color: #1e293b;
  outline: none;
  transition: all 0.15s;
}
.rc-input:focus { border-color: #3b82f6; box-shadow: 0 0 0 3px rgba(59,130,246,0.1); }

/* ── Rule cards grid ── */
.rc-rule-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
  gap: 14px;
}

/* ── Rule edit card ── */
.rc-rule-card {
  border: 1.5px solid #e2e8f0;
  border-radius: 12px;
  padding: 14px;
  transition: border-color 0.15s, box-shadow 0.15s;
}
.rc-rule-card:focus-within {
  border-color: #93c5fd;
  box-shadow: 0 0 0 3px rgba(59,130,246,0.08);
}
.rc-rule-card-head {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin-bottom: 10px;
}
.rc-rule-icon {
  width: 34px;
  height: 34px;
  border-radius: 9px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.rc-rule-icon--sm { width: 28px; height: 28px; border-radius: 7px; }
.rc-rule-name { font-size: 13px; font-weight: 700; color: #1e293b; }
.rc-rule-desc { font-size: 11px; color: #94a3b8; margin-top: 1px; }

.rc-textarea {
  width: 100%;
  padding: 8px 10px;
  border: 1.5px solid #e2e8f0;
  border-radius: 8px;
  font-family: 'JetBrains Mono', 'Fira Code', ui-monospace, monospace;
  font-size: 12px;
  line-height: 1.6;
  color: #334155;
  background: #f8fafc;
  resize: vertical;
  outline: none;
  transition: all 0.15s;
}
.rc-textarea:focus {
  border-color: #93c5fd;
  background: #fff;
  box-shadow: 0 0 0 3px rgba(59,130,246,0.06);
}
.rc-textarea::placeholder { color: #94a3b8; font-size: 11px; }

/* ── Detail view ── */
.rc-detail { display: flex; flex-direction: column; gap: 18px; }
.rc-detail-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
}
.rc-detail-ver { display: flex; align-items: center; gap: 10px; }
.rc-ver-badge {
  font-size: 15px;
  font-weight: 800;
  color: #0f172a;
}
.rc-detail-by { font-size: 12px; color: #94a3b8; }
.rc-detail-time { font-size: 12px; color: #94a3b8; margin-top: 2px; }
.rc-detail-actions { display: flex; gap: 8px; }

/* ── View card ── */
.rc-view-card {
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 14px;
  transition: all 0.15s;
}
.rc-view-card:hover { border-color: #cbd5e1; box-shadow: 0 2px 8px rgba(0,0,0,0.04); }
.rc-view-card-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.rc-view-card-label { font-size: 13px; font-weight: 600; color: #334155; flex: 1; }
.rc-view-card-status {
  font-size: 10px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 6px;
}
.rc-view-card-status--on { background: #ecfdf5; color: #059669; }
.rc-view-card-status--off { background: #f1f5f9; color: #94a3b8; }

.rc-view-code {
  margin: 0;
  padding: 10px;
  border-radius: 8px;
  background: #f8fafc;
  border: 1px solid #f1f5f9;
  font-family: 'JetBrains Mono', 'Fira Code', ui-monospace, monospace;
  font-size: 11px;
  line-height: 1.6;
  color: #334155;
  white-space: pre-wrap;
  word-break: break-word;
  max-height: 200px;
  overflow-y: auto;
}
.rc-view-empty {
  font-size: 11px;
  color: #94a3b8;
  font-style: italic;
  padding: 4px 0;
}

/* ── Raw JSON toggle ── */
.rc-raw-toggle {
  border-top: 1px solid #f1f5f9;
  padding-top: 14px;
}
.rc-raw-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 8px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  font-size: 12px;
  font-weight: 500;
  color: #64748b;
  cursor: pointer;
  transition: all 0.15s;
}
.rc-raw-btn:hover { background: #f1f5f9; color: #475569; }
.rc-raw-json {
  margin: 12px 0 0;
  padding: 14px;
  border-radius: 10px;
  background: #0f172a;
  color: #e2e8f0;
  font-family: 'JetBrains Mono', 'Fira Code', ui-monospace, monospace;
  font-size: 11px;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
  max-height: 400px;
  overflow-y: auto;
}
.rc-expand-enter-active, .rc-expand-leave-active { transition: all 0.25s ease; }
.rc-expand-enter-from, .rc-expand-leave-to { opacity: 0; max-height: 0; margin-top: 0; }

/* ── Main empty ── */
.rc-main-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  min-height: 300px;
  gap: 10px;
}
.rc-main-empty-illust {
  width: 72px;
  height: 72px;
  border-radius: 20px;
  background: linear-gradient(135deg, #f1f5f9, #e2e8f0);
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 4px;
}
.rc-main-empty-icon { width: 36px; height: 36px; color: #94a3b8; }
.rc-main-empty-title { font-size: 15px; font-weight: 700; color: #475569; }
.rc-main-empty-desc { font-size: 12px; color: #94a3b8; text-align: center; max-width: 280px; }
</style>
