<template>
  <div class="relative" ref="menuRef">
    <!-- Trigger button -->
    <button
      class="um-trigger"
      :class="{ 'um-trigger--open': open }"
      @click="open = !open"
    >
      <div class="um-avatar" :class="roleBadgeColor">
        {{ initial }}
      </div>
      <span class="um-name">{{ displayName }}</span>
      <svg class="um-chevron" :class="{ 'rotate-180': open }" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24">
        <path stroke-linecap="round" stroke-linejoin="round" d="M19.5 8.25l-7.5 7.5-7.5-7.5" />
      </svg>
    </button>

    <!-- Dropdown -->
    <transition
      enter-active-class="transition duration-150 ease-out"
      enter-from-class="transform scale-95 opacity-0 -translate-y-1"
      enter-to-class="transform scale-100 opacity-100 translate-y-0"
      leave-active-class="transition duration-100 ease-in"
      leave-from-class="transform scale-100 opacity-100 translate-y-0"
      leave-to-class="transform scale-95 opacity-0 -translate-y-1"
    >
      <div v-if="open" class="um-dropdown">
        <!-- User info card -->
        <div class="um-info">
          <div class="um-info-avatar" :class="roleBadgeColor">
            {{ initial }}
          </div>
          <div class="um-info-text">
            <p class="um-info-name">{{ displayName }}</p>
            <p class="um-info-username">@{{ auth.username || '—' }}</p>
          </div>
        </div>

        <!-- Role & tenant badges -->
        <div class="um-badges">
          <span class="um-badge" :class="roleBadgeBg">{{ roleLabel }}</span>
          <span v-if="tenantName" class="um-badge um-badge--tenant">{{ tenantName }}</span>
        </div>

        <div class="um-divider" />

        <!-- Menu items -->
        <button class="um-item" @click="goProfile">
          <svg class="um-item-icon" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 6a3.75 3.75 0 11-7.5 0 3.75 3.75 0 017.5 0zM4.501 20.118a7.5 7.5 0 0114.998 0A17.933 17.933 0 0112 21.75c-2.676 0-5.216-.584-7.499-1.632z"/>
          </svg>
          个人信息
        </button>
        <button class="um-item" @click="goSettings">
          <svg class="um-item-icon" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" d="M9.594 3.94c.09-.542.56-.94 1.11-.94h2.593c.55 0 1.02.398 1.11.94l.213 1.281c.063.374.313.686.645.87.074.04.147.083.22.127.324.196.72.257 1.075.124l1.217-.456a1.125 1.125 0 011.37.49l1.296 2.247a1.125 1.125 0 01-.26 1.431l-1.003.827c-.293.24-.438.613-.431.992a6.759 6.759 0 010 .255c-.007.378.138.75.43.99l1.005.828c.424.35.534.954.26 1.43l-1.298 2.247a1.125 1.125 0 01-1.369.491l-1.217-.456c-.355-.133-.75-.072-1.076.124a6.57 6.57 0 01-.22.128c-.331.183-.581.495-.644.869l-.213 1.28c-.09.543-.56.941-1.11.941h-2.594c-.55 0-1.02-.398-1.11-.94l-.213-1.281c-.062-.374-.312-.686-.644-.87a6.52 6.52 0 01-.22-.127c-.325-.196-.72-.257-1.076-.124l-1.217.456a1.125 1.125 0 01-1.369-.49l-1.297-2.247a1.125 1.125 0 01.26-1.431l1.004-.827c.292-.24.437-.613.43-.992a6.932 6.932 0 010-.255c.007-.378-.138-.75-.43-.99l-1.004-.828a1.125 1.125 0 01-.26-1.43l1.297-2.247a1.125 1.125 0 011.37-.491l1.216.456c.356.133.751.072 1.076-.124.072-.044.146-.087.22-.128.332-.183.582-.495.644-.869l.214-1.281z"/>
            <path stroke-linecap="round" stroke-linejoin="round" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"/>
          </svg>
          账号设置
        </button>

        <div class="um-divider" />

        <button class="um-item um-item--danger" @click="handleLogout">
          <svg class="um-item-icon" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 9V5.25A2.25 2.25 0 0013.5 3h-6a2.25 2.25 0 00-2.25 2.25v13.5A2.25 2.25 0 007.5 21h6a2.25 2.25 0 002.25-2.25V15m3 0l3-3m0 0l-3-3m3 3H9"/>
          </svg>
          退出登录
        </button>
      </div>
    </transition>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthState } from '@/composables/useAuthState.js'

const router = useRouter()
const authState = useAuthState()
const auth = authState.auth
const authProfile = authState.authProfile
const open = ref(false)
const menuRef = ref(null)

const displayName = computed(() => auth.value?.display_name || auth.value?.username || '用户')
const tenantName = computed(() => auth.value?.tenant_name || null)
const isSysAdmin = computed(() => authProfile.value.isSysAdmin)
const isTenantAdmin = computed(() => authProfile.value.isTenantAdmin)
const isOperator = computed(() => !isSysAdmin.value && !isTenantAdmin.value && authProfile.value.hasOperator)
const isSearcher = computed(() => !isSysAdmin.value && !isTenantAdmin.value && !authProfile.value.hasOperator && authProfile.value.hasSearcher)

const roleLabel = computed(() => authProfile.value.roleLabel)
const initial = computed(() => displayName.value?.[0]?.toUpperCase() || 'U')

const roleBadgeColor = computed(() => {
  if (isSysAdmin.value) return 'bg-purple-600'
  if (isTenantAdmin.value) return 'bg-blue-600'
  if (isOperator.value) return 'bg-emerald-600'
  if (isSearcher.value) return 'bg-amber-600'
  return 'bg-slate-500'
})

const roleBadgeBg = computed(() => {
  if (isSysAdmin.value) return 'um-badge--purple'
  if (isTenantAdmin.value) return 'um-badge--blue'
  if (isOperator.value) return 'um-badge--green'
  if (isSearcher.value) return 'um-badge--amber'
  return 'um-badge--gray'
})

function goProfile() {
  open.value = false
  router.push('/profile')
}

function goSettings() {
  open.value = false
  router.push('/profile')
}

async function handleLogout() {
  open.value = false
  await authState.logout()
  router.push('/login')
}

function onClickOutside(e) {
  if (menuRef.value && !menuRef.value.contains(e.target)) {
    open.value = false
  }
}

onMounted(() => document.addEventListener('click', onClickOutside, true))
onUnmounted(() => document.removeEventListener('click', onClickOutside, true))
</script>

<style scoped>
/* ── Trigger ── */
.um-trigger {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 8px 4px 4px;
  border-radius: 12px;
  border: 1.5px solid transparent;
  cursor: pointer;
  transition: all 0.15s;
  background: transparent;
}
.um-trigger:hover {
  background: #f1f5f9;
}
.um-trigger--open {
  background: #f1f5f9;
  border-color: #e2e8f0;
}

.um-avatar {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 800;
  color: #fff;
  flex-shrink: 0;
  letter-spacing: 0.02em;
}

.um-name {
  font-size: 13px;
  font-weight: 600;
  color: #1e293b;
  max-width: 100px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
@media (max-width: 640px) {
  .um-name { display: none; }
}

.um-chevron {
  width: 13px;
  height: 13px;
  color: #94a3b8;
  transition: transform 0.2s;
  flex-shrink: 0;
}

/* ── Dropdown ── */
.um-dropdown {
  position: absolute;
  right: 0;
  top: calc(100% + 8px);
  width: 260px;
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  box-shadow: 0 8px 30px rgba(0,0,0,0.08), 0 2px 8px rgba(0,0,0,0.04);
  z-index: 100;
  overflow: hidden;
}

/* ── User info card ── */
.um-info {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px;
  background: linear-gradient(135deg, #f8fafc, #f1f5f9);
}
.um-info-avatar {
  width: 42px;
  height: 42px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  font-weight: 800;
  color: #fff;
  flex-shrink: 0;
  box-shadow: 0 2px 8px rgba(0,0,0,0.15);
}
.um-info-text {
  flex: 1;
  min-width: 0;
}
.um-info-name {
  font-size: 14px;
  font-weight: 700;
  color: #0f172a;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.um-info-username {
  font-size: 11px;
  color: #94a3b8;
  margin-top: 2px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* ── Badges ── */
.um-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 0 16px 12px;
  background: linear-gradient(135deg, #f8fafc, #f1f5f9);
}
.um-badge {
  font-size: 10px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 6px;
  letter-spacing: 0.02em;
}
.um-badge--purple { background: rgba(147,51,234,0.1); color: #7c3aed; }
.um-badge--blue { background: rgba(59,130,246,0.1); color: #2563eb; }
.um-badge--green { background: rgba(16,185,129,0.1); color: #059669; }
.um-badge--amber { background: rgba(245,158,11,0.1); color: #d97706; }
.um-badge--gray { background: #f1f5f9; color: #64748b; }
.um-badge--tenant { background: #f1f5f9; color: #64748b; }

/* ── Divider ── */
.um-divider {
  height: 1px;
  background: #f1f5f9;
  margin: 4px 0;
}

/* ── Menu items ── */
.um-item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 9px 16px;
  font-size: 13px;
  font-weight: 500;
  color: #475569;
  border: none;
  background: transparent;
  cursor: pointer;
  transition: all 0.1s;
  text-align: left;
}
.um-item:hover {
  background: #f8fafc;
  color: #1e293b;
}
.um-item--danger {
  color: #ef4444;
}
.um-item--danger:hover {
  background: #fef2f2;
  color: #dc2626;
}
.um-item-icon {
  width: 16px;
  height: 16px;
  flex-shrink: 0;
}
</style>
