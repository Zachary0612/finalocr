<template>
  <AppShell>
    <div class="ai-page">
      <!-- ── Sidebar (ChatGPT style) ── -->
      <aside class="ai-sidebar" :class="{ collapsed: !sidebarOpen }">
        <div class="sb-header">
          <button class="sb-toggle" @click="sidebarOpen = !sidebarOpen">
            <svg fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M3.75 6.75h16.5M3.75 12h16.5m-16.5 5.25h16.5"/>
            </svg>
          </button>
          <template v-if="sidebarOpen">
            <span class="sb-title">启智 AI</span>
            <button class="sb-new-chat" @click="newConversation" title="新对话">
              <svg fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15"/></svg>
            </button>
          </template>
        </div>

        <template v-if="sidebarOpen">
          <div class="sb-history">
            <div v-if="!conversations.length" class="sb-empty">开始新对话</div>
            <div v-for="c in conversations" :key="c.id"
              class="sb-hist-item" :class="{ active: c.id === activeConvId }"
              @click="switchConversation(c.id)">
              <svg class="sb-hist-icon" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M7.5 8.25h9m-9 3H12m-9.75 1.51c0 1.6 1.123 2.994 2.707 3.227 1.087.16 2.185.283 3.293.369V21l4.076-4.076a1.526 1.526 0 011.037-.443 48.282 48.282 0 005.68-.494c1.584-.233 2.707-1.626 2.707-3.228V6.741c0-1.602-1.123-2.995-2.707-3.228A48.394 48.394 0 0012 3c-2.392 0-4.744.175-7.043.513C3.373 3.746 2.25 5.14 2.25 6.741v6.018z"/></svg>
              <span class="sb-hist-title">{{ c.title }}</span>
              <span class="sb-hist-time">{{ formatTime(c.updatedAt) }}</span>
              <button class="sb-hist-del" @click.stop="deleteConversation(c.id)" title="删除">
                <svg fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
              </button>
            </div>
          </div>
        </template>
      </aside>

      <!-- ── Chat main ── -->
      <main class="ai-main">
        <div class="chat-scroll" ref="chatContainerRef">
          <!-- Empty state -->
          <div v-if="!messages.length" class="chat-empty">
            <div class="chat-empty-icon">
              <svg fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09z"/>
              </svg>
            </div>
            <p class="chat-empty-title">有什么可以帮助你的？</p>
            <p class="chat-empty-sub">直接提问即全库问答，点 <b>+</b> 选择批次可指定范围</p>
            <div class="chat-hints">
              <button v-for="h in quickHints" :key="h" @click="handleSend(h)" class="chat-hint">{{ h }}</button>
            </div>
          </div>

          <!-- Messages -->
          <div v-else class="chat-messages">
            <template v-for="(msg, idx) in messages" :key="idx">
              <div v-if="msg.role === 'user'" class="msg msg-user">
                <div class="msg-user-wrap">
                  <div v-if="editingIdx === idx" class="msg-edit-box">
                    <textarea v-model="editText" rows="2" class="msg-edit-input" @keydown.enter.exact.prevent="confirmEdit(idx)"></textarea>
                    <div class="msg-edit-actions">
                      <button class="msg-edit-btn save" @click="confirmEdit(idx)">保存</button>
                      <button class="msg-edit-btn cancel" @click="cancelEdit()">取消</button>
                    </div>
                  </div>
                  <div v-else class="msg-bubble-user">{{ msg.content }}</div>
                  <span v-if="msg.created_at" class="msg-time msg-time-user">{{ formatMsgTime(msg.created_at) }}</span>
                  <div v-if="editingIdx !== idx" class="msg-actions msg-actions-user">
                    <button @click="startEdit(idx)" title="编辑">
                      <svg fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M16.862 4.487l1.687-1.688a1.875 1.875 0 112.652 2.652L10.582 16.07a4.5 4.5 0 01-1.897 1.13L6 18l.8-2.685a4.5 4.5 0 011.13-1.897l8.932-8.931z"/></svg>
                    </button>
                    <button @click="copyMsg(idx)" :title="copiedIdx === idx ? '已复制' : '复制'">
                      <svg v-if="copiedIdx !== idx" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M15.666 3.888A2.25 2.25 0 0013.5 2.25h-3c-1.03 0-1.9.693-2.166 1.638m7.332 0c.055.194.084.4.084.612v0a.75.75 0 01-.75.75H9.75a.75.75 0 01-.75-.75v0c0-.212.03-.418.084-.612m7.332 0c.646.049 1.288.11 1.927.184 1.1.128 1.907 1.077 1.907 2.185V19.5a2.25 2.25 0 01-2.25 2.25H6.75A2.25 2.25 0 014.5 19.5V6.257c0-1.108.806-2.057 1.907-2.185a48.208 48.208 0 011.927-.184"/></svg>
                      <svg v-else fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5"/></svg>
                    </button>
                    <button @click="deleteMsg(idx)" title="撤回">
                      <svg fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M14.74 9l-.346 9m-4.788 0L9.26 9m9.968-3.21c.342.052.682.107 1.022.166m-1.022-.165L18.16 19.673a2.25 2.25 0 01-2.244 2.077H8.084a2.25 2.25 0 01-2.244-2.077L4.772 5.79m14.456 0a48.108 48.108 0 00-3.478-.397m-12 .562c.34-.059.68-.114 1.022-.165m0 0a48.11 48.11 0 013.478-.397m7.5 0v-.916c0-1.18-.91-2.164-2.09-2.201a51.964 51.964 0 00-3.32 0c-1.18.037-2.09 1.022-2.09 2.201v.916m7.5 0a48.667 48.667 0 00-7.5 0"/></svg>
                    </button>
                  </div>
                </div>
              </div>
              <div v-else class="msg msg-ai">
                <div class="msg-avatar">
                  <svg fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09z"/></svg>
                </div>
                <div class="msg-ai-body">
                  <div class="msg-content md-body" v-html="renderMd(msg.content)"></div>
                  <span v-if="msg.created_at" class="msg-time">{{ formatMsgTime(msg.created_at) }}</span>
                  <div class="msg-actions msg-actions-ai">
                    <button @click="copyMsg(idx)" :title="copiedIdx === idx ? '已复制' : '复制'">
                      <svg v-if="copiedIdx !== idx" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M15.666 3.888A2.25 2.25 0 0013.5 2.25h-3c-1.03 0-1.9.693-2.166 1.638m7.332 0c.055.194.084.4.084.612v0a.75.75 0 01-.75.75H9.75a.75.75 0 01-.75-.75v0c0-.212.03-.418.084-.612m7.332 0c.646.049 1.288.11 1.927.184 1.1.128 1.907 1.077 1.907 2.185V19.5a2.25 2.25 0 01-2.25 2.25H6.75A2.25 2.25 0 014.5 19.5V6.257c0-1.108.806-2.057 1.907-2.185a48.208 48.208 0 011.927-.184"/></svg>
                      <svg v-else fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5"/></svg>
                    </button>
                    <button @click="deleteMsg(idx)" title="删除">
                      <svg fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M14.74 9l-.346 9m-4.788 0L9.26 9m9.968-3.21c.342.052.682.107 1.022.166m-1.022-.165L18.16 19.673a2.25 2.25 0 01-2.244 2.077H8.084a2.25 2.25 0 01-2.244-2.077L4.772 5.79m14.456 0a48.108 48.108 0 00-3.478-.397m-12 .562c.34-.059.68-.114 1.022-.165m0 0a48.11 48.11 0 013.478-.397m7.5 0v-.916c0-1.18-.91-2.164-2.09-2.201a51.964 51.964 0 00-3.32 0c-1.18.037-2.09 1.022-2.09 2.201v.916m7.5 0a48.667 48.667 0 00-7.5 0"/></svg>
                    </button>
                  </div>
                </div>
              </div>
            </template>

            <div v-if="loading" class="msg msg-ai">
              <div class="msg-avatar pulse">
                <svg fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09z"/></svg>
              </div>
              <div class="msg-loading"><span></span><span></span><span></span></div>
            </div>
          </div>
        </div>

        <!-- Scope indicator -->
        <div v-if="selectedBatchIds.size" class="scope-bar">
          <svg fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" class="scope-icon"><path stroke-linecap="round" stroke-linejoin="round" d="M2.25 12.75V12A2.25 2.25 0 014.5 9.75h15A2.25 2.25 0 0121.75 12v.75m-8.69-6.44l-2.12-2.12a1.5 1.5 0 00-1.061-.44H4.5A2.25 2.25 0 002.25 6v12a2.25 2.25 0 002.25 2.25h15A2.25 2.25 0 0021.75 18V9a2.25 2.25 0 00-2.25-2.25h-5.379a1.5 1.5 0 01-1.06-.44z"/></svg>
          <span>已选 {{ selectedBatchIds.size }} 个批次</span>
          <button @click="selectedBatchIds.clear()">清空</button>
        </div>

        <!-- Input dock -->
        <div class="chat-input-dock">
          <div class="chat-input-box">
            <!-- Batch picker trigger -->
            <div class="bp-wrap">
              <button class="input-action bp-trigger" @click="showBatchPicker = !showBatchPicker" title="选择批次">
                <svg fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15"/></svg>
                <span v-if="selectedBatchIds.size" class="bp-badge">{{ selectedBatchIds.size }}</span>
              </button>
              <div v-if="showBatchPicker" class="bp-overlay" @click="showBatchPicker = false"></div>
              <div v-if="showBatchPicker" class="bp-popover">
                <div class="bp-head">
                  <span class="bp-head-title">选择批次</span>
                  <span v-if="selectedBatchIds.size" class="bp-head-count">已选 {{ selectedBatchIds.size }}</span>
                  <button v-if="selectedBatchIds.size" class="bp-head-clear" @click="selectedBatchIds.clear()">清空</button>
                </div>
                <!-- Filters -->
                <div class="bp-filters">
                  <input v-model.trim="batchSearch" placeholder="搜索批次 ID..." class="bp-filter-input" @click.stop />
                  <select v-model="batchFilterStatus" class="bp-filter-select" @click.stop>
                    <option value="">全部状态</option>
                    <option value="done">已完成</option>
                    <option value="processing">处理中</option>
                    <option value="pending">等待中</option>
                    <option value="failed">失败</option>
                  </select>
                  <select v-model="batchFilterTime" class="bp-filter-select" @click.stop>
                    <option value="">全部时间</option>
                    <option value="today">今天</option>
                    <option value="week">近一周</option>
                    <option value="month">近一月</option>
                  </select>
                </div>
                <div class="bp-list">
                  <div v-if="batchesLoading" class="bp-empty">加载中...</div>
                  <div v-else-if="!filteredBatches.length" class="bp-empty">暂无匹配批次</div>
                  <label v-else v-for="b in filteredBatches" :key="b.batch_id" class="bp-item" :class="{ active: selectedBatchIds.has(b.batch_id) }">
                    <input type="checkbox" :checked="selectedBatchIds.has(b.batch_id)" @change="toggleBatch(b.batch_id)" />
                    <div class="bp-item-info">
                      <span class="bp-item-id">{{ b.batch_id.slice(-12) }}</span>
                      <span class="bp-item-meta">
                        <span class="bp-dot" :class="statusClass(b.status)"></span>
                        {{ statusLabel(b.status) }}
                        <span class="bp-sep">·</span>
                        {{ b.file_count || b.page_count || 0 }} 文件
                        <span class="bp-sep">·</span>
                        {{ formatShortDate(b.created_at) }}
                      </span>
                    </div>
                  </label>
                </div>
              </div>
            </div>
            <button class="input-action" @click="doSummarize" :disabled="loading || !selectedBatchIds.size" title="总结选中批次">
              <svg fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m0 12.75h7.5m-7.5 3H12M10.5 2.25H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z"/></svg>
            </button>
            <button class="input-action" @click="doClassify" :disabled="loading || !selectedBatchIds.size" title="文档分类">
              <svg fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9.568 3H5.25A2.25 2.25 0 003 5.25v4.318c0 .597.237 1.17.659 1.591l9.581 9.581c.699.699 1.78.872 2.607.33a18.095 18.095 0 005.223-5.223c.542-.827.369-1.908-.33-2.607L11.16 3.66A2.25 2.25 0 009.568 3z"/><path stroke-linecap="round" stroke-linejoin="round" d="M6 6h.008v.008H6V6z"/></svg>
            </button>
            <textarea v-model="chatInput" ref="chatInputRef" rows="1"
              @keydown.enter.exact.prevent="handleSend()"
              @input="autoResizeInput"
              :placeholder="selectedBatchIds.size ? `已选 ${selectedBatchIds.size} 个批次，输入问题...` : '有问必答，输入你的问题...'"
              :disabled="loading"></textarea>
            <button class="input-send" @click="handleSend()" :disabled="loading || !chatInput.trim()">
              <svg fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4.5 10.5L12 3m0 0l7.5 7.5M12 3v18"/></svg>
            </button>
          </div>
          <p class="chat-input-tip">未选批次 = 全库问答 · 输入"搜索：关键词"检索 · 点 <b>+</b> 指定批次范围</p>
        </div>
      </main>
    </div>
  </AppShell>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, reactive, watch } from 'vue'
import { marked } from 'marked'
import AppShell from '@/layouts/AppShell.vue'
import { aiChat, aiSummarize, aiSearch, aiClassify, listBatches, listConversations, getConversation, saveConversation, deleteConversationApi } from '@/api/ai'

marked.setOptions({ breaks: true, gfm: true })
function renderMd(text) { return text ? marked.parse(text) : '' }
function formatMsgTime(ts) {
  if (!ts) return ''
  const d = new Date(ts)
  const now = new Date()
  const hm = d.toTimeString().slice(0, 5)
  if (d.toDateString() === now.toDateString()) return hm
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${m}-${day} ${hm}`
}

// ── Conversation helpers ──
function genId() { return Date.now().toString(36) + Math.random().toString(36).slice(2, 6) }
function deriveTitle(msgs) {
  const first = msgs.find(m => m.role === 'user')
  if (!first) return '新对话'
  const t = first.content.slice(0, 30)
  return t.length < first.content.length ? t + '...' : t
}
function formatTime(ts) {
  if (!ts) return ''
  const d = new Date(ts), now = new Date()
  if (d.toDateString() === now.toDateString()) return d.toTimeString().slice(0, 5)
  const y = d.getFullYear(), m = String(d.getMonth() + 1).padStart(2, '0'), day = String(d.getDate()).padStart(2, '0')
  return y === now.getFullYear() ? `${m}-${day}` : `${y}-${m}-${day}`
}
let _saveTimer = null
function debouncedSaveToServer() {
  clearTimeout(_saveTimer)
  _saveTimer = setTimeout(() => persistCurrent(), 800)
}

// ── Sidebar ──
const sidebarOpen = ref(true)
const batches = ref([])
const batchesLoading = ref(false)
const batchSearch = ref('')
const selectedBatchIds = reactive(new Set())
const showBatchPicker = ref(false)
const batchFilterStatus = ref('')
const batchFilterTime = ref('')

const filteredBatches = computed(() => {
  let list = batches.value
  const q = batchSearch.value.toLowerCase()
  if (q) list = list.filter(b => (b.batch_id || '').toLowerCase().includes(q))
  if (batchFilterStatus.value) list = list.filter(b => b.status === batchFilterStatus.value)
  if (batchFilterTime.value) {
    const now = Date.now()
    const cutoff = { today: 86400000, week: 604800000, month: 2592000000 }[batchFilterTime.value] || 0
    if (cutoff) list = list.filter(b => b.created_at && (now - new Date(b.created_at).getTime()) < cutoff)
  }
  return list
})
function toggleBatch(id) { selectedBatchIds.has(id) ? selectedBatchIds.delete(id) : selectedBatchIds.add(id) }
function statusClass(s) { return s === 'done' ? 'done' : s === 'failed' ? 'fail' : s === 'processing' ? 'proc' : 'other' }
function statusLabel(s) { return { done: '已完成', processing: '处理中', pending: '等待中', failed: '失败' }[s] || s || '未知' }
function formatShortDate(ts) {
  if (!ts) return ''
  const d = new Date(ts)
  return `${d.getMonth() + 1}-${d.getDate()}`
}

// ── Conversations (database-backed) ──
const conversations = ref([])
const activeConvId = ref(null)

async function persistCurrent() {
  if (!activeConvId.value || !messages.value.length) return
  const title = deriveTitle(messages.value)
  try {
    await saveConversation({
      conversation_id: activeConvId.value,
      title,
      messages: messages.value,
    })
    // Update sidebar list entry
    const idx = conversations.value.findIndex(c => c.id === activeConvId.value)
    const meta = { id: activeConvId.value, title, updatedAt: new Date().toISOString(), messageCount: messages.value.length }
    if (idx >= 0) conversations.value[idx] = meta
    else conversations.value.unshift(meta)
    conversations.value.sort((a, b) => new Date(b.updatedAt) - new Date(a.updatedAt))
  } catch (e) {
    console.warn('Failed to save conversation:', e)
  }
}

async function newConversation() {
  await persistCurrent()
  activeConvId.value = genId()
  messages.value = []
}

async function switchConversation(id) {
  if (id === activeConvId.value) return
  await persistCurrent()
  try {
    const { data } = await getConversation(id)
    activeConvId.value = data.id
    messages.value = data.messages || []
    await scrollBottom()
  } catch (e) {
    console.warn('Failed to load conversation:', e)
  }
}

async function deleteConversation(id) {
  try { await deleteConversationApi(id) } catch { /* ignore */ }
  conversations.value = conversations.value.filter(c => c.id !== id)
  if (id === activeConvId.value) await newConversation()
}

// ── Chat ──
const messages = ref([])
const chatInput = ref('')
const loading = ref(false)
const chatContainerRef = ref(null)
const chatInputRef = ref(null)
const quickHints = ['总结这些文档的主要内容', '列出所有发文单位和日期', '搜索：春运']

watch(messages, () => { if (messages.value.length) debouncedSaveToServer() }, { deep: true })

async function handleSend(text) {
  const msg = (text || chatInput.value || '').trim()
  if (!msg || loading.value) return
  chatInput.value = ''
  if (!activeConvId.value) activeConvId.value = genId()
  messages.value.push({ role: 'user', content: msg, created_at: Date.now() })
  await scrollBottom()
  loading.value = true
  try {
    const searchMatch = msg.match(/^搜索[：:]\s*(.+)/s)
    if (searchMatch) { await doSearchInChat(searchMatch[1].trim()) }
    else { await doChatReply(msg) }
  } catch (e) {
    messages.value.push({ role: 'assistant', content: `请求失败: ${e?.response?.data?.detail || e.message}`, created_at: Date.now() })
  } finally { loading.value = false; await scrollBottom() }
}

async function doChatReply(msg) {
  const history = messages.value.slice(0, -1).filter(m => m.role !== 'system').map(m => ({ role: m.role, content: m.content }))
  const { data } = await aiChat({ batch_ids: [...selectedBatchIds], message: msg, history })
  messages.value.push({ role: 'assistant', content: data.content, created_at: Date.now() })
}

async function doSearchInChat(query) {
  const params = { rerank: true }
  if (selectedBatchIds.size) params.batch_ids = [...selectedBatchIds].join(',')
  const { data } = await aiSearch(query, params)
  const items = data.items || []
  if (!items.length) { messages.value.push({ role: 'assistant', content: `没有找到与"${query}"相关的内容。`, created_at: Date.now() }); return }
  let md = `找到 **${data.total}** 条与"${query}"相关的结果：\n\n`
  items.slice(0, 10).forEach((item, i) => {
    if (item.type === 'page') {
      md += `**${i + 1}.** 批次 \`${(item.batch_id || '').slice(-12)}\` 第 ${(item.page_index ?? 0) + 1} 页\n> ${(item.snippet || '').slice(0, 200)}\n\n`
    } else {
      md += `**${i + 1}.** 档案 \`${item.archive_no || ''}\` — ${item.title || ''}\n\n`
    }
  })
  if (data.total > 10) md += `_...还有 ${data.total - 10} 条结果_\n`
  messages.value.push({ role: 'assistant', content: md, created_at: Date.now() })
}

async function doSummarize() {
  if (!selectedBatchIds.size || loading.value) return
  if (!activeConvId.value) activeConvId.value = genId()
  messages.value.push({ role: 'user', content: `请总结选中的 ${selectedBatchIds.size} 个批次`, created_at: Date.now() })
  await scrollBottom(); loading.value = true
  try {
    const { data } = await aiSummarize({ batch_ids: [...selectedBatchIds] })
    messages.value.push({ role: 'assistant', content: data.summary, created_at: Date.now() })
  } catch (e) {
    messages.value.push({ role: 'assistant', content: `总结失败: ${e?.response?.data?.detail || e.message}`, created_at: Date.now() })
  } finally { loading.value = false; await scrollBottom() }
}

async function doClassify() {
  if (!selectedBatchIds.size || loading.value) return
  if (!activeConvId.value) activeConvId.value = genId()
  const bids = [...selectedBatchIds]
  messages.value.push({ role: 'user', content: `请对选中的 ${bids.length} 个批次进行文档分类`, created_at: Date.now() })
  await scrollBottom(); loading.value = true
  try {
    const allRows = []
    for (const bid of bids.slice(0, 5)) {
      const { data } = await aiClassify({ batch_id: bid })
      if (data.error) { allRows.push(`**批次 ${bid.slice(-12)}**: ${data.error}`); continue }
      for (const c of (data.classifications || [])) {
        allRows.push(c)
      }
    }
    if (!allRows.length) {
      messages.value.push({ role: 'assistant', content: '未找到可分类的文档。', created_at: Date.now() })
    } else if (typeof allRows[0] === 'string') {
      messages.value.push({ role: 'assistant', content: allRows.join('\n'), created_at: Date.now() })
    } else {
      let md = `**文档分类结果** (共 ${allRows.length} 个文档)\n\n`
      md += '| # | 题名 | 文种 | 主题 | 建议路径 | 理由 |\n|---|------|------|------|----------|------|\n'
      allRows.forEach((c, i) => {
        const title = (c.title || '未知').slice(0, 20)
        md += `| ${i + 1} | ${title} | ${c.doc_kind} | ${c.subject} | ${c.folder} | ${c.reason} |\n`
      })
      messages.value.push({ role: 'assistant', content: md, created_at: Date.now() })
    }
  } catch (e) {
    messages.value.push({ role: 'assistant', content: `分类失败: ${e?.response?.data?.detail || e.message}`, created_at: Date.now() })
  } finally { loading.value = false; await scrollBottom() }
}

// ── Message actions: edit / copy / delete ──
const editingIdx = ref(-1)
const editText = ref('')
const copiedIdx = ref(-1)

function startEdit(idx) {
  editingIdx.value = idx
  editText.value = messages.value[idx].content
}
function cancelEdit() { editingIdx.value = -1; editText.value = '' }
function confirmEdit(idx) {
  const txt = editText.value.trim()
  if (!txt) return
  messages.value[idx].content = txt
  editingIdx.value = -1
  editText.value = ''
}
async function copyMsg(idx) {
  try {
    await navigator.clipboard.writeText(messages.value[idx].content)
    copiedIdx.value = idx
    setTimeout(() => { if (copiedIdx.value === idx) copiedIdx.value = -1 }, 2000)
  } catch { /* fallback: ignore */ }
}
function deleteMsg(idx) {
  messages.value.splice(idx, 1)
}

async function scrollBottom() { await nextTick(); chatContainerRef.value?.scrollTo({ top: chatContainerRef.value.scrollHeight, behavior: 'smooth' }) }
function autoResizeInput() { const el = chatInputRef.value; if (!el) return; el.style.height = 'auto'; el.style.height = Math.min(el.scrollHeight, 120) + 'px' }

onMounted(async () => {
  // Load conversations from server
  try {
    const { data } = await listConversations()
    conversations.value = data.items || []
    if (conversations.value.length) {
      const first = conversations.value[0]
      activeConvId.value = first.id
      try {
        const { data: full } = await getConversation(first.id)
        messages.value = full.messages || []
      } catch { messages.value = [] }
    } else {
      activeConvId.value = genId()
    }
  } catch {
    activeConvId.value = genId()
  }

  batchesLoading.value = true
  try { const { data } = await listBatches({ page: 1, page_size: 500 }); batches.value = data.items || data || [] }
  catch { batches.value = [] }
  finally { batchesLoading.value = false }
  await scrollBottom()
})
</script>

<style scoped>
/* ── Layout ── */
.ai-page { display: flex; height: calc(100vh - 3rem); background: #f7f8fa; }

/* ── Sidebar (light) ── */
.ai-sidebar { width: 260px; flex-shrink: 0; background: #f8fafc; border-right: 1px solid #e2e8f0; display: flex; flex-direction: column; transition: width .2s; overflow: hidden; }
.ai-sidebar.collapsed { width: 48px; }
.sb-header { display: flex; align-items: center; gap: 8px; padding: 14px 12px; border-bottom: 1px solid #e2e8f0; }
.sb-toggle { width: 28px; height: 28px; border-radius: 6px; border: none; background: transparent; color: #64748b; cursor: pointer; display: flex; align-items: center; justify-content: center; transition: background .15s; }
.sb-toggle svg { width: 16px; height: 16px; }
.sb-toggle:hover { background: #e2e8f0; color: #334155; }
.sb-title { font-size: 14px; font-weight: 600; color: #1e293b; letter-spacing: .3px; }
.sb-new-chat { margin-left: auto; width: 28px; height: 28px; border-radius: 6px; border: 1px solid #cbd5e1; background: #fff; color: #64748b; cursor: pointer; display: flex; align-items: center; justify-content: center; transition: all .15s; }
.sb-new-chat:hover { background: #f1f5f9; color: #3b82f6; border-color: #93c5fd; }
.sb-new-chat svg { width: 14px; height: 14px; }

/* History list */
.sb-history { flex: 1; overflow-y: auto; padding: 4px 8px; }
.sb-empty { font-size: 12px; color: #94a3b8; text-align: center; padding: 32px 0; }
.sb-hist-item { display: flex; align-items: center; gap: 8px; padding: 8px 10px; border-radius: 8px; cursor: pointer; transition: background .12s; position: relative; margin-bottom: 2px; }
.sb-hist-item:hover { background: #e2e8f0; }
.sb-hist-item.active { background: #e0f2fe; }
.sb-hist-icon { width: 16px; height: 16px; color: #94a3b8; flex-shrink: 0; }
.sb-hist-item.active .sb-hist-icon { color: #3b82f6; }
.sb-hist-title { flex: 1; font-size: 13px; color: #334155; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0; }
.sb-hist-item.active .sb-hist-title { color: #1d4ed8; font-weight: 500; }
.sb-hist-time { font-size: 10px; color: #94a3b8; flex-shrink: 0; }
.sb-hist-del { display: none; width: 20px; height: 20px; border: none; background: transparent; color: #94a3b8; cursor: pointer; border-radius: 4px; align-items: center; justify-content: center; flex-shrink: 0; padding: 0; }
.sb-hist-del svg { width: 12px; height: 12px; }
.sb-hist-item:hover .sb-hist-del { display: flex; }
.sb-hist-del:hover { color: #ef4444; background: #fef2f2; }

/* ── Chat main ── */
.ai-main { flex: 1; display: flex; flex-direction: column; min-width: 0; background: #f7f8fa; }
.chat-scroll { flex: 1; overflow-y: auto; }

/* Empty state */
.chat-empty { display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100%; padding: 40px 20px; text-align: center; }
.chat-empty-icon { width: 56px; height: 56px; border-radius: 16px; background: linear-gradient(135deg, #3b82f6, #6366f1); display: flex; align-items: center; justify-content: center; margin-bottom: 16px; }
.chat-empty-icon svg { width: 28px; height: 28px; color: #fff; }
.chat-empty-title { font-size: 18px; font-weight: 700; color: #1e293b; margin-bottom: 4px; }
.chat-empty-sub { font-size: 13px; color: #94a3b8; max-width: 320px; }
.chat-hints { display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; margin-top: 24px; }
.chat-hint { padding: 8px 16px; border-radius: 20px; border: 1px solid #e2e8f0; background: #fff; font-size: 12px; color: #475569; cursor: pointer; transition: all .15s; }
.chat-hint:hover { border-color: #93c5fd; color: #3b82f6; background: #f0f7ff; }

/* Messages */
.chat-messages { max-width: 780px; margin: 0 auto; padding: 24px 32px 16px 20px; }
.msg { margin-bottom: 20px; }
.msg-user { display: flex; justify-content: flex-end; }
.msg-user-wrap { display: flex; flex-direction: column; align-items: flex-end; max-width: 75%; }
.msg-bubble-user { background: #3b82f6; color: #fff; padding: 10px 16px; border-radius: 18px 18px 4px 18px; font-size: 14px; line-height: 1.6; white-space: pre-wrap; word-break: break-word; }
.msg-ai { display: flex; gap: 12px; align-items: flex-start; }
.msg-ai-body { flex: 1; min-width: 0; }

/* Message action buttons */
.msg-actions { display: flex; gap: 2px; opacity: 0; transition: opacity .15s; margin-top: 4px; }
.msg:hover .msg-actions { opacity: 1; }
.msg-actions button { width: 26px; height: 26px; border: none; background: transparent; color: #94a3b8; cursor: pointer; display: flex; align-items: center; justify-content: center; border-radius: 6px; transition: all .12s; padding: 0; }
.msg-actions button:hover { background: #f1f5f9; color: #475569; }
.msg-actions button svg { width: 14px; height: 14px; }
.msg-actions-user { justify-content: flex-end; }
.msg-actions-ai { justify-content: flex-start; }
.msg-time { display: block; font-size: 10px; color: #b0b8c1; margin-top: 2px; }
.msg-time-user { text-align: right; }

/* Edit inline */
.msg-edit-box { width: 100%; }
.msg-edit-input { width: 100%; border: 1.5px solid #93c5fd; border-radius: 12px; padding: 8px 12px; font-size: 14px; line-height: 1.5; color: #1e293b; background: #fff; resize: none; outline: none; min-height: 44px; }
.msg-edit-input:focus { box-shadow: 0 0 0 3px rgba(59,130,246,.1); }
.msg-edit-actions { display: flex; gap: 6px; margin-top: 6px; justify-content: flex-end; }
.msg-edit-btn { padding: 4px 14px; border-radius: 8px; border: none; font-size: 12px; cursor: pointer; font-weight: 500; transition: all .12s; }
.msg-edit-btn.save { background: #3b82f6; color: #fff; }
.msg-edit-btn.save:hover { background: #2563eb; }
.msg-edit-btn.cancel { background: #f1f5f9; color: #64748b; }
.msg-edit-btn.cancel:hover { background: #e2e8f0; }
.msg-avatar { width: 28px; height: 28px; border-radius: 8px; background: linear-gradient(135deg, #3b82f6, #6366f1); display: flex; align-items: center; justify-content: center; flex-shrink: 0; margin-top: 2px; }
.msg-avatar svg { width: 14px; height: 14px; color: #fff; }
.msg-avatar.pulse { animation: avatarPulse 1.5s ease-in-out infinite; }
@keyframes avatarPulse { 0%,100% { opacity: 1; } 50% { opacity: .5; } }
.msg-content { flex: 1; min-width: 0; font-size: 14px; color: #334155; line-height: 1.7; }
.msg-loading { display: flex; gap: 4px; padding: 12px 0; }
.msg-loading span { width: 6px; height: 6px; border-radius: 50%; background: #94a3b8; animation: dotBounce .8s ease-in-out infinite; }
.msg-loading span:nth-child(2) { animation-delay: .15s; }
.msg-loading span:nth-child(3) { animation-delay: .3s; }
@keyframes dotBounce { 0%,80%,100% { transform: translateY(0); } 40% { transform: translateY(-6px); } }

/* Scope indicator bar */
.scope-bar { display: flex; align-items: center; gap: 8px; padding: 6px 24px; background: #eff6ff; border-top: 1px solid #dbeafe; font-size: 12px; color: #1d4ed8; }
.scope-icon { width: 14px; height: 14px; flex-shrink: 0; }
.scope-bar button { font-size: 11px; color: #3b82f6; background: none; border: none; cursor: pointer; margin-left: auto; }
.scope-bar button:hover { text-decoration: underline; color: #1d4ed8; }

/* Batch picker popover */
.bp-wrap { position: relative; flex-shrink: 0; }
.bp-trigger { position: relative; }
.bp-badge { position: absolute; top: -2px; right: -2px; min-width: 16px; height: 16px; padding: 0 4px; border-radius: 8px; background: #3b82f6; color: #fff; font-size: 10px; font-weight: 700; line-height: 16px; text-align: center; pointer-events: none; }
.bp-overlay { position: fixed; top: 0; left: 0; right: 0; bottom: 0; z-index: 40; }
.bp-popover { position: absolute; bottom: calc(100% + 8px); left: 0; z-index: 50; width: 380px; max-height: 480px; background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; box-shadow: 0 12px 40px rgba(0,0,0,.15); display: flex; flex-direction: column; overflow: hidden; }
.bp-head { display: flex; align-items: center; gap: 8px; padding: 14px 16px 10px; border-bottom: 1px solid #f0f0f0; }
.bp-head-title { font-size: 14px; font-weight: 600; color: #1e293b; }
.bp-head-count { font-size: 11px; color: #3b82f6; font-weight: 600; margin-left: auto; }
.bp-head-clear { font-size: 11px; color: #ef4444; background: none; border: none; cursor: pointer; padding: 0; }
.bp-head-clear:hover { text-decoration: underline; }
.bp-filters { display: flex; gap: 6px; padding: 8px 12px; flex-wrap: wrap; }
.bp-filter-input { flex: 1; min-width: 120px; height: 30px; border: 1px solid #e2e8f0; border-radius: 6px; padding: 0 8px; font-size: 12px; color: #334155; background: #f8fafc; outline: none; transition: border .15s; }
.bp-filter-input:focus { border-color: #93c5fd; box-shadow: 0 0 0 2px rgba(59,130,246,.08); }
.bp-filter-select { height: 30px; border: 1px solid #e2e8f0; border-radius: 6px; padding: 0 6px; font-size: 11px; color: #475569; background: #f8fafc; outline: none; cursor: pointer; }
.bp-filter-select:focus { border-color: #93c5fd; }
.bp-list { flex: 1; overflow-y: auto; padding: 4px 8px 8px; max-height: 320px; }
.bp-empty { font-size: 12px; color: #94a3b8; text-align: center; padding: 24px 0; }
.bp-item { display: flex; align-items: center; gap: 8px; padding: 7px 8px; border-radius: 8px; cursor: pointer; transition: background .12s; }
.bp-item:hover { background: #f1f5f9; }
.bp-item.active { background: #eff6ff; }
.bp-item input[type=checkbox] { width: 15px; height: 15px; accent-color: #3b82f6; cursor: pointer; flex-shrink: 0; }
.bp-item-info { min-width: 0; flex: 1; }
.bp-item-id { display: block; font-size: 12px; font-weight: 500; color: #334155; font-family: ui-monospace, SFMono-Regular, monospace; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.bp-item-meta { display: flex; align-items: center; gap: 4px; font-size: 10px; color: #94a3b8; margin-top: 2px; }
.bp-sep { color: #cbd5e1; }
.bp-dot { width: 6px; height: 6px; border-radius: 50%; }
.bp-dot.done { background: #22c55e; }
.bp-dot.proc { background: #3b82f6; }
.bp-dot.fail { background: #ef4444; }
.bp-dot.other { background: #f59e0b; }

/* Input dock */
.chat-input-dock { padding: 12px 24px 16px; background: #f7f8fa; }
.chat-input-box { max-width: 780px; margin: 0 auto; display: flex; align-items: flex-end; gap: 0; background: #fff; border: 1px solid #d1d5db; border-radius: 16px; padding: 4px 4px 4px 8px; transition: border .15s, box-shadow .15s; }
.chat-input-box:focus-within { border-color: #93c5fd; box-shadow: 0 0 0 3px rgba(59,130,246,.1); }
.chat-input-box textarea { flex: 1; border: none; outline: none; resize: none; font-size: 14px; line-height: 1.5; padding: 8px 8px; color: #1e293b; background: transparent; max-height: 120px; min-height: 36px; }
.chat-input-box textarea::placeholder { color: #94a3b8; }
.input-action { width: 34px; height: 34px; border-radius: 10px; border: none; background: transparent; color: #94a3b8; cursor: pointer; display: flex; align-items: center; justify-content: center; transition: all .15s; flex-shrink: 0; }
.input-action:hover:not(:disabled) { background: #f1f5f9; color: #475569; }
.input-action:disabled { opacity: .3; cursor: not-allowed; }
.input-action svg { width: 18px; height: 18px; }
.input-send { width: 34px; height: 34px; border-radius: 10px; border: none; background: #3b82f6; color: #fff; cursor: pointer; display: flex; align-items: center; justify-content: center; transition: all .15s; flex-shrink: 0; }
.input-send:hover:not(:disabled) { background: #2563eb; }
.input-send:disabled { background: #e2e8f0; color: #94a3b8; cursor: not-allowed; }
.input-send svg { width: 16px; height: 16px; }
.chat-input-tip { max-width: 780px; margin: 6px auto 0; font-size: 11px; color: #b0b8c1; text-align: center; }

/* ── Markdown ── */
:deep(.md-body h1) { font-size: 1.15rem; font-weight: 700; margin: .8rem 0 .4rem; color: #1e293b; }
:deep(.md-body h2) { font-size: 1.05rem; font-weight: 700; margin: .7rem 0 .35rem; color: #334155; }
:deep(.md-body h3) { font-size: .95rem; font-weight: 600; margin: .6rem 0 .25rem; color: #475569; }
:deep(.md-body p) { margin: .3rem 0; }
:deep(.md-body ul), :deep(.md-body ol) { margin: .3rem 0; padding-left: 1.4em; }
:deep(.md-body li) { margin: .1rem 0; }
:deep(.md-body li::marker) { color: #94a3b8; }
:deep(.md-body strong) { font-weight: 600; color: #1e293b; }
:deep(.md-body hr) { border: none; border-top: 1px solid #e2e8f0; margin: .6rem 0; }
:deep(.md-body blockquote) { border-left: 3px solid #cbd5e1; padding: .2rem .75rem; margin: .4rem 0; color: #64748b; background: #f8fafc; border-radius: 0 6px 6px 0; font-size: 13px; }
:deep(.md-body table) { width: 100%; border-collapse: collapse; margin: .5rem 0; font-size: 13px; }
:deep(.md-body th), :deep(.md-body td) { border: 1px solid #e2e8f0; padding: 6px 10px; text-align: left; }
:deep(.md-body th) { background: #f1f5f9; font-weight: 600; color: #334155; }
:deep(.md-body tr:nth-child(even)) { background: #fafbfc; }
:deep(.md-body code) { font-size: 12px; background: #f1f5f9; padding: 1px 5px; border-radius: 4px; color: #6366f1; font-family: ui-monospace, SFMono-Regular, monospace; }
:deep(.md-body pre) { background: #1e293b; color: #e2e8f0; padding: 12px 16px; border-radius: 10px; overflow-x: auto; margin: .5rem 0; }
:deep(.md-body pre code) { background: none; padding: 0; color: inherit; }
</style>
