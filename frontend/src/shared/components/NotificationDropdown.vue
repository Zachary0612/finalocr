<template>
  <div class="relative" ref="dropdownRef">
    <!-- Bell button -->
    <button
      class="relative rounded-lg p-1.5 text-gray-400 transition hover:bg-gray-100 hover:text-gray-600"
      @click="toggleDropdown"
    >
      <svg class="h-[18px] w-[18px]" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
        <path stroke-linecap="round" stroke-linejoin="round" d="M14.857 17.082a23.848 23.848 0 005.454-1.31A8.967 8.967 0 0118 9.75v-.7V9A6 6 0 006 9v.75a8.967 8.967 0 01-2.312 6.022c1.733.64 3.56 1.085 5.455 1.31m5.714 0a24.255 24.255 0 01-5.714 0m5.714 0a3 3 0 11-5.714 0" />
      </svg>
      <span
        v-if="unreadCount > 0"
        class="absolute -right-0.5 -top-0.5 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-red-500 px-1 text-[10px] font-bold text-white ring-2 ring-white"
      >{{ unreadCount > 99 ? '99+' : unreadCount }}</span>
    </button>

    <!-- Dropdown panel -->
    <Transition
      enter-active-class="transition duration-150 ease-out"
      enter-from-class="opacity-0 scale-95 -translate-y-1"
      enter-to-class="opacity-100 scale-100 translate-y-0"
      leave-active-class="transition duration-100 ease-in"
      leave-from-class="opacity-100 scale-100 translate-y-0"
      leave-to-class="opacity-0 scale-95 -translate-y-1"
    >
      <div
        v-if="open"
        class="absolute right-0 top-full z-50 mt-2 w-[360px] overflow-hidden rounded-xl border border-[var(--gov-border)] bg-white shadow-xl"
      >
        <!-- Header -->
        <div class="flex items-center justify-between border-b border-[var(--gov-border)] px-4 py-3">
          <h3 class="text-[14px] font-bold text-[var(--gov-text)]">消息通知</h3>
          <button
            v-if="unreadCount > 0"
            @click="handleMarkAllRead"
            class="text-[12px] text-[var(--gov-primary)] hover:underline"
          >全部已读</button>
        </div>

        <!-- List -->
        <div class="max-h-[380px] overflow-y-auto">
          <div v-if="loading" class="flex items-center justify-center py-8">
            <div class="h-5 w-5 animate-spin rounded-full border-2 border-slate-200 border-t-blue-500"></div>
          </div>
          <div v-else-if="!notifications.length" class="flex flex-col items-center justify-center py-10 text-center">
            <svg class="mb-2 h-10 w-10 text-slate-200" fill="none" stroke="currentColor" stroke-width="1.2" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M14.857 17.082a23.848 23.848 0 005.454-1.31A8.967 8.967 0 0118 9.75v-.7V9A6 6 0 006 9v.75a8.967 8.967 0 01-2.312 6.022c1.733.64 3.56 1.085 5.455 1.31m5.714 0a24.255 24.255 0 01-5.714 0m5.714 0a3 3 0 11-5.714 0" />
            </svg>
            <p class="text-xs text-[var(--gov-text-muted)]">暂无消息</p>
          </div>
          <div v-else>
            <div
              v-for="n in notifications"
              :key="n.id"
              class="flex cursor-pointer items-start gap-3 border-b border-[var(--gov-border)] px-4 py-3 transition hover:bg-slate-50"
              :class="{ 'bg-blue-50/40': !n.is_read }"
              @click="handleClickNotification(n)"
            >
              <div class="mt-1 flex-shrink-0">
                <span v-if="n.type === 'batch_assigned'" class="flex h-7 w-7 items-center justify-center rounded-full bg-blue-100">
                  <svg class="h-3.5 w-3.5 text-blue-600" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4"/></svg>
                </span>
                <span v-else-if="n.type === 'task_assigned'" class="flex h-7 w-7 items-center justify-center rounded-full bg-amber-100">
                  <svg class="h-3.5 w-3.5 text-amber-600" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2"/></svg>
                </span>
                <span v-else class="flex h-7 w-7 items-center justify-center rounded-full bg-slate-100">
                  <svg class="h-3.5 w-3.5 text-slate-500" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
                </span>
              </div>
              <div class="min-w-0 flex-1">
                <p class="truncate text-[13px] font-medium text-[var(--gov-text)]" :class="{ 'font-bold': !n.is_read }">{{ n.title }}</p>
                <p v-if="n.content" class="mt-0.5 truncate text-[12px] text-[var(--gov-text-muted)]">{{ n.content }}</p>
                <p class="mt-1 text-[11px] text-slate-400">{{ formatTime(n.created_at) }}</p>
              </div>
              <div v-if="!n.is_read" class="mt-2 h-2 w-2 flex-shrink-0 rounded-full bg-blue-500"></div>
            </div>
          </div>
        </div>
      </div>
    </Transition>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { listNotifications, getUnreadNotificationCount, markNotificationRead, markAllNotificationsRead } from '@/api/archive'

const router = useRouter()
const dropdownRef = ref(null)
const open = ref(false)
const loading = ref(false)
const notifications = ref([])
const unreadCount = ref(0)

const POLL_MS = 30000
let pollTimer = null

function toggleDropdown() {
  open.value = !open.value
  if (open.value) {
    loadNotifications()
  }
}

async function loadNotifications() {
  loading.value = true
  try {
    const { data } = await listNotifications({ page_size: 30 })
    notifications.value = data?.items || []
    unreadCount.value = data?.unread ?? 0
  } catch {
    notifications.value = []
  } finally {
    loading.value = false
  }
}

async function refreshUnreadCount() {
  try {
    const { data } = await getUnreadNotificationCount()
    unreadCount.value = data?.count ?? 0
  } catch {
    // silent
  }
}

async function handleClickNotification(n) {
  if (!n.is_read) {
    try {
      await markNotificationRead(n.id)
      n.is_read = true
      unreadCount.value = Math.max(0, unreadCount.value - 1)
    } catch {
      // silent
    }
  }
  open.value = false
  if (n.link) {
    router.push(n.link)
  }
}

async function handleMarkAllRead() {
  try {
    await markAllNotificationsRead()
    notifications.value.forEach(n => { n.is_read = true })
    unreadCount.value = 0
  } catch {
    // silent
  }
}

function formatTime(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  const now = new Date()
  const diff = now - d
  if (diff < 60000) return '刚刚'
  if (diff < 3600000) return `${Math.floor(diff / 60000)} 分钟前`
  if (diff < 86400000) return `${Math.floor(diff / 3600000)} 小时前`
  if (diff < 604800000) return `${Math.floor(diff / 86400000)} 天前`
  return d.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' })
}

function handleClickOutside(e) {
  if (dropdownRef.value && !dropdownRef.value.contains(e.target)) {
    open.value = false
  }
}

onMounted(() => {
  refreshUnreadCount()
  pollTimer = setInterval(() => {
    if (!document.hidden) refreshUnreadCount()
  }, POLL_MS)
  document.addEventListener('click', handleClickOutside)
})

onBeforeUnmount(() => {
  if (pollTimer) clearInterval(pollTimer)
  document.removeEventListener('click', handleClickOutside)
})
</script>
