<template>
  <AppShell>
    <div class="org-page animate-slide-up">
      <!-- Page header -->
      <div class="org-header">
        <div>
          <h1 class="org-title">组织与用户管理</h1>
          <p class="org-subtitle">租户管理、用户列表、注册审核、角色能力配置</p>
        </div>
        <div class="org-header-actions">
          <button v-if="isSysAdmin" @click="openCreateTenant" class="org-btn org-btn--outline">
            <svg class="org-btn-icon" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15"/></svg>
            新建租户
          </button>
          <button @click="openCreateUser" class="org-btn org-btn--primary">
            <svg class="org-btn-icon" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M19 7.5v3m0 0v3m0-3h3m-3 0h-3m-2.25-4.125a3.375 3.375 0 11-6.75 0 3.375 3.375 0 016.75 0zM4 19.235v-.11a6.375 6.375 0 0112.75 0v.109A12.318 12.318 0 0110.374 21c-2.331 0-4.512-.645-6.374-1.766z"/></svg>
            添加用户
          </button>
        </div>
      </div>

      <!-- Tab navigation -->
      <div class="org-tabs">
        <button
          v-for="tab in tabs"
          :key="tab.key"
          class="org-tab"
          :class="{ 'org-tab--active': activeTab === tab.key }"
          @click="activeTab = tab.key"
        >
          <component :is="tab.icon" class="org-tab-icon" />
          {{ tab.label }}
          <span v-if="tab.count != null" class="org-tab-count">{{ tab.count }}</span>
        </button>
      </div>

      <!-- ═══ Tenants Tab ═══ -->
      <div v-if="activeTab === 'tenants'" class="org-content">
        <div class="org-card">
          <div class="org-card-header">
            <h2 class="org-card-title">
              <svg class="org-section-icon" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3.75 21h16.5M4.5 3h15M5.25 3v18m13.5-18v18M9 6.75h1.5m-1.5 3h1.5m-1.5 3h1.5m3-6H15m-1.5 3H15m-1.5 3H15M9 21v-3.375c0-.621.504-1.125 1.125-1.125h3.75c.621 0 1.125.504 1.125 1.125V21"/></svg>
              租户列表
            </h2>
            <span class="org-card-badge">{{ tenants.length }} 个租户</span>
          </div>
          <div class="org-tenant-grid">
            <div
              v-for="t in tenants"
              :key="t.id"
              class="org-tenant-card"
              :class="{ 'org-tenant-card--selected': selectedTenantId === t.id }"
              @click="selectTenant(t.id)"
            >
              <div class="org-tenant-card-top">
                <div class="org-tenant-avatar" :class="tenantAvatarColor(t)">
                  {{ (t.name || t.id || '?')[0].toUpperCase() }}
                </div>
                <div class="org-tenant-info">
                  <p class="org-tenant-name">{{ t.name || t.id }}</p>
                  <p class="org-tenant-id">{{ t.id }}</p>
                </div>
                <button @click.stop="openEditTenant(t)" class="org-icon-btn" title="编辑租户">
                  <svg fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M16.862 4.487l1.687-1.688a1.875 1.875 0 112.652 2.652L10.582 16.07a4.5 4.5 0 01-1.897 1.13L6 18l.8-2.685a4.5 4.5 0 011.13-1.897l8.932-8.931z"/></svg>
                </button>
              </div>
              <div class="org-tenant-card-bottom">
                <div class="org-tenant-stat">
                  <span class="org-tenant-stat-value">{{ t.user_count ?? 0 }}</span>
                  <span class="org-tenant-stat-label">用户</span>
                </div>
                <span class="org-status-dot" :class="t.status === 'disabled' ? 'org-status-dot--red' : 'org-status-dot--green'" />
                <span class="org-tenant-status">{{ t.status === 'disabled' ? '已停用' : '运行中' }}</span>
                <span class="org-tenant-time">{{ formatDate(t.created_at) }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- ═══ Users Tab ═══ -->
      <div v-if="activeTab === 'users'" class="org-content">
        <!-- Filters -->
        <div class="org-filters">
          <div class="org-search-wrap">
            <svg class="org-search-icon" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M21 21l-5.197-5.197m0 0A7.5 7.5 0 105.196 5.196a7.5 7.5 0 0010.607 10.607z"/></svg>
            <input v-model="userSearch" placeholder="搜索用户名或显示名..." class="org-search-input" />
          </div>
          <select v-if="isSysAdmin" v-model="filterTenantId" class="org-filter-select">
            <option value="">全部租户</option>
            <option v-for="t in tenants" :key="t.id" :value="t.id">{{ t.name || t.id }}</option>
          </select>
          <select v-model="filterRole" class="org-filter-select">
            <option value="">全部角色</option>
            <option value="tenant_admin">租户管理员</option>
            <option value="member">普通成员</option>
          </select>
        </div>

        <!-- User cards -->
        <div class="org-card">
          <div class="org-card-header">
            <h2 class="org-card-title">
              <svg class="org-section-icon" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M15 19.128a9.38 9.38 0 002.625.372 9.337 9.337 0 004.121-.952 4.125 4.125 0 00-7.533-2.493M15 19.128v-.003c0-1.113-.285-2.16-.786-3.07M15 19.128v.106A12.318 12.318 0 018.624 21c-2.331 0-4.512-.645-6.374-1.766l-.001-.109a6.375 6.375 0 0111.964-3.07M12 6.375a3.375 3.375 0 11-6.75 0 3.375 3.375 0 016.75 0zm8.25 2.25a2.625 2.625 0 11-5.25 0 2.625 2.625 0 015.25 0z"/></svg>
              用户列表
            </h2>
            <span class="org-card-badge">{{ filteredUsers.length }} 人</span>
          </div>
          <div v-if="usersLoading" class="org-loading">
            <div v-for="i in 4" :key="i" class="org-skeleton-row">
              <div class="org-skeleton org-skeleton--circle"></div>
              <div class="org-skeleton org-skeleton--bar" style="width:120px"></div>
              <div class="org-skeleton org-skeleton--bar" style="width:80px"></div>
              <div class="org-skeleton org-skeleton--bar" style="width:60px"></div>
            </div>
          </div>
          <div v-else-if="!filteredUsers.length" class="org-empty">
            <p>暂无匹配用户</p>
          </div>
          <div v-else class="org-user-table">
            <div class="org-user-thead">
              <span style="width:44px"></span>
              <span style="flex:1.2">用户</span>
              <span style="flex:0.8">所属租户</span>
              <span style="flex:0.8">角色</span>
              <span style="flex:1">能力</span>
              <span style="width:80px;text-align:center">状态</span>
              <span style="width:80px;text-align:right">操作</span>
            </div>
            <div
              v-for="u in pagedUsers"
              :key="u.id"
              class="org-user-row"
            >
              <div class="org-user-avatar" :class="userAvatarColor(u)">
                {{ (u.display_name || u.username || '?')[0].toUpperCase() }}
              </div>
              <div style="flex:1.2;min-width:0">
                <p class="org-user-name">{{ u.display_name || u.username }}</p>
                <p class="org-user-sub">{{ u.username }}</p>
              </div>
              <div style="flex:0.8">
                <span class="org-tenant-tag">{{ getTenantLabel(u.tenant_id) }}</span>
              </div>
              <div style="flex:0.8">
                <span class="org-role-badge" :class="roleBadgeClass(u)">{{ u.role_label }}</span>
              </div>
              <div style="flex:1">
                <span class="org-cap-text">{{ u.capability_label || '-' }}</span>
              </div>
              <div style="width:80px;text-align:center">
                <span class="org-status-pill" :class="u.status === 'pending_approval' ? 'org-status-pill--amber' : 'org-status-pill--green'">
                  {{ u.status === 'pending_approval' ? '待审核' : '正常' }}
                </span>
              </div>
              <div style="width:80px;text-align:right">
                <button @click="openEditUser(u)" class="org-action-link">编辑</button>
              </div>
            </div>
          </div>
          <!-- Pagination -->
          <div v-if="filteredUsers.length > userPageSize" class="org-pagination">
            <button :disabled="userPage <= 1" @click="userPage--" class="org-page-btn">&lt;</button>
            <span class="org-page-info">{{ userPage }} / {{ userTotalPages }}</span>
            <button :disabled="userPage >= userTotalPages" @click="userPage++" class="org-page-btn">&gt;</button>
          </div>
        </div>
      </div>

      <!-- ═══ Pending Tab ═══ -->
      <div v-if="activeTab === 'pending'" class="org-content">
        <div class="org-card">
          <div class="org-card-header">
            <h2 class="org-card-title">
              <svg class="org-section-icon" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 6v6h4.5m4.5 0a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
              待审核注册
            </h2>
            <span class="org-card-badge">{{ pendingUsers.length }} 人</span>
          </div>
          <div v-if="pendingLoading" class="org-loading"><div class="org-skeleton-row" v-for="i in 3" :key="i"><div class="org-skeleton org-skeleton--circle"></div><div class="org-skeleton org-skeleton--bar" style="width:200px"></div></div></div>
          <div v-else-if="!pendingUsers.length" class="org-empty">
            <svg class="org-empty-icon" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
            <p>暂无待审核账号</p>
            <p class="org-empty-hint">所有注册请求已处理完毕</p>
          </div>
          <div v-else class="org-pending-list">
            <div v-for="u in pendingUsers" :key="u.id" class="org-pending-card">
              <div class="org-pending-left">
                <div class="org-user-avatar org-avatar--amber">{{ (u.display_name || u.username || '?')[0].toUpperCase() }}</div>
                <div>
                  <p class="org-user-name">{{ u.display_name || u.username }}</p>
                  <p class="org-user-sub">{{ u.username }} · {{ describeUserRole(u) }}</p>
                  <p class="org-user-sub" style="color:var(--gov-primary)">机构: {{ u.tenant_id || 'default' }}</p>
                </div>
              </div>
              <div class="org-pending-actions">
                <button @click="approve(u.id)" class="org-btn org-btn--sm org-btn--success">通过</button>
                <button @click="reject(u.id)" class="org-btn org-btn--sm org-btn--danger">驳回</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- ═══ Tenant Dialog ═══ -->
    <div v-if="tenantEditing" class="gov-modal-backdrop" @click.self="tenantEditing = false">
      <div class="org-dialog">
        <div class="org-dialog-header">
          <h3>{{ tenantFormMode === 'create' ? '新建租户' : '编辑租户' }}</h3>
          <button @click="tenantEditing = false" class="org-dialog-close">&times;</button>
        </div>
        <div class="org-dialog-body">
          <div class="org-field">
            <label>租户标识</label>
            <input v-model.trim="tenantForm.id" :disabled="tenantFormMode !== 'create'" placeholder="例如 archive_cn" class="org-input" :class="{ 'org-input--disabled': tenantFormMode !== 'create' }" />
            <p class="org-hint">仅支持小写字母、数字、下划线和横线（2-64位）</p>
          </div>
          <div class="org-field">
            <label>租户名称</label>
            <input v-model.trim="tenantForm.name" placeholder="租户显示名称" class="org-input" />
          </div>
          <div v-if="tenantFormMode !== 'create'" class="org-field">
            <label>状态</label>
            <select v-model="tenantForm.status" class="org-input">
              <option value="active">启用</option>
              <option value="disabled">停用</option>
            </select>
          </div>
          <p v-if="tenantOpMsg" class="org-error">{{ tenantOpMsg }}</p>
        </div>
        <div class="org-dialog-footer">
          <button @click="tenantEditing = false" class="org-btn org-btn--outline">取消</button>
          <button @click="saveTenant" :disabled="tenantSaving || !tenantForm.id || !tenantForm.name" class="org-btn org-btn--primary">{{ tenantSaving ? '保存中...' : '保存' }}</button>
        </div>
      </div>
    </div>

    <!-- ═══ User Dialog ═══ -->
    <div v-if="userEditing" class="gov-modal-backdrop" @click.self="userEditing = null">
      <div class="org-dialog org-dialog--wide">
        <div class="org-dialog-header">
          <div>
            <h3>{{ userFormMode === 'create' ? '添加用户' : '编辑用户' }}</h3>
            <p v-if="userEditing && userFormMode !== 'create'" class="org-dialog-sub">{{ userEditing.username }}</p>
          </div>
          <button @click="userEditing = null" class="org-dialog-close">&times;</button>
        </div>
        <div class="org-dialog-body">
          <div class="org-field-grid">
            <div class="org-field">
              <label>角色</label>
              <select v-model="userEditForm.role" class="org-input">
                <option value="member">普通成员</option>
                <option value="tenant_admin">租户管理员</option>
              </select>
            </div>
            <div class="org-field">
              <label>显示名</label>
              <input v-model.trim="userEditForm.display_name" class="org-input" placeholder="用户显示名称" />
            </div>
          </div>
          <div class="org-field">
            <label>所属租户</label>
            <select v-model="userEditForm.tenant_id" class="org-input" :disabled="!isSysAdmin">
              <option v-for="t in tenantOptions" :key="t.id" :value="t.id">{{ t.name || t.id }}（{{ t.id }}）</option>
            </select>
            <p v-if="!isSysAdmin" class="org-hint">租户管理员只能管理当前租户用户</p>
          </div>
          <div class="org-field">
            <label>能力配置</label>
            <div class="org-caps-row">
              <label class="org-checkbox">
                <input type="checkbox" v-model="capOperator" />
                <span class="org-checkbox-mark"></span>
                导入员（生产链）
              </label>
              <label class="org-checkbox">
                <input type="checkbox" v-model="capSearcher" />
                <span class="org-checkbox-mark"></span>
                检录员（检索链）
              </label>
            </div>
            <p class="org-hint">租户管理员默认同时具备生产链和检索链能力；普通成员通过能力组合确定岗位。</p>
          </div>
          <div class="org-field">
            <label>重置密码（可选）</label>
            <input v-model.trim="userEditForm.new_password" type="password" class="org-input" placeholder="留空不修改" />
          </div>
          <p v-if="userOpMsg" class="org-error">{{ userOpMsg }}</p>
        </div>
        <div class="org-dialog-footer">
          <button @click="userEditing = null" class="org-btn org-btn--outline">取消</button>
          <button @click="saveUser" :disabled="userSaving" class="org-btn org-btn--primary">{{ userSaving ? '保存中...' : '保存' }}</button>
        </div>
      </div>
    </div>
  </AppShell>
</template>

<script setup>
import { computed, h, onMounted, ref, watch } from 'vue'

import AppShell from '@/layouts/AppShell.vue'
import { listUsers, setUserRole, setDisplayName } from '@/api/admin'
import { resetUserPassword } from '@/api/auth'
import { createTenant, listTenants, updateTenant, assignUserToTenant } from '@/api/tenants.js'
import { useAuthState } from '@/composables/useAuthState'
import { buildAuthProfile } from '@/utils/authz.js'
import { formatDateTime } from '@/utils/datetime'

const auth = useAuthState()
const isSysAdmin = computed(() => Boolean(auth.authProfile.value?.isSysAdmin))

// ─── Tab Icons (render functions) ───
const IconBuilding = (_, { attrs }) => h('svg', { ...attrs, fill: 'none', stroke: 'currentColor', 'stroke-width': '1.8', viewBox: '0 0 24 24', innerHTML: '<path stroke-linecap="round" stroke-linejoin="round" d="M3.75 21h16.5M4.5 3h15M5.25 3v18m13.5-18v18M9 6.75h1.5m-1.5 3h1.5m-1.5 3h1.5m3-6H15m-1.5 3H15m-1.5 3H15M9 21v-3.375c0-.621.504-1.125 1.125-1.125h3.75c.621 0 1.125.504 1.125 1.125V21"/>' })
const IconUsers = (_, { attrs }) => h('svg', { ...attrs, fill: 'none', stroke: 'currentColor', 'stroke-width': '1.8', viewBox: '0 0 24 24', innerHTML: '<path stroke-linecap="round" stroke-linejoin="round" d="M15 19.128a9.38 9.38 0 002.625.372 9.337 9.337 0 004.121-.952 4.125 4.125 0 00-7.533-2.493M15 19.128v-.003c0-1.113-.285-2.16-.786-3.07M15 19.128v.106A12.318 12.318 0 018.624 21c-2.331 0-4.512-.645-6.374-1.766l-.001-.109a6.375 6.375 0 0111.964-3.07M12 6.375a3.375 3.375 0 11-6.75 0 3.375 3.375 0 016.75 0zm8.25 2.25a2.625 2.625 0 11-5.25 0 2.625 2.625 0 015.25 0z"/>' })
const IconClock = (_, { attrs }) => h('svg', { ...attrs, fill: 'none', stroke: 'currentColor', 'stroke-width': '1.8', viewBox: '0 0 24 24', innerHTML: '<path stroke-linecap="round" stroke-linejoin="round" d="M12 6v6h4.5m4.5 0a9 9 0 11-18 0 9 9 0 0118 0z"/>' })

// ─── Tabs ───
const activeTab = ref('tenants')
const tabs = computed(() => {
  const list = []
  if (isSysAdmin.value) list.push({ key: 'tenants', label: '租户管理', icon: IconBuilding, count: tenants.value.length })
  list.push({ key: 'users', label: '用户列表', icon: IconUsers, count: allUsers.value.length })
  list.push({ key: 'pending', label: '待审核', icon: IconClock, count: pendingUsers.value.length || null })
  return list
})

// ─── Tenants ───
const tenants = ref([])
const tenantsLoading = ref(false)
const selectedTenantId = ref(null)
const tenantEditing = ref(false)
const tenantFormMode = ref('create')
const tenantForm = ref({ id: '', name: '', status: 'active' })
const tenantSaving = ref(false)
const tenantOpMsg = ref('')

const tenantColors = ['bg-blue-600', 'bg-purple-600', 'bg-emerald-600', 'bg-amber-600', 'bg-rose-600', 'bg-cyan-600']
function tenantAvatarColor(t) { return tenantColors[(t.id || '').length % tenantColors.length] }

function selectTenant(id) {
  selectedTenantId.value = selectedTenantId.value === id ? null : id
  if (selectedTenantId.value) {
    filterTenantId.value = id
    activeTab.value = 'users'
  }
}

function openCreateTenant() {
  tenantFormMode.value = 'create'
  tenantForm.value = { id: '', name: '', status: 'active' }
  tenantOpMsg.value = ''
  tenantEditing.value = true
}

function openEditTenant(t) {
  tenantFormMode.value = 'edit'
  tenantForm.value = { id: t.id || '', name: t.name || '', status: t.status || 'active' }
  tenantOpMsg.value = ''
  tenantEditing.value = true
}

async function loadTenants() {
  tenantsLoading.value = true
  try {
    const res = await listTenants()
    tenants.value = (res.data?.items || [])
  } catch { tenants.value = [] }
  finally { tenantsLoading.value = false }
}

async function saveTenant() {
  tenantOpMsg.value = ''
  if (tenantFormMode.value === 'create') {
    const id = String(tenantForm.value.id || '').trim().toLowerCase()
    tenantForm.value.id = id
    if (!/^[a-z0-9_-]{2,64}$/.test(id)) { tenantOpMsg.value = '租户标识不合法：仅支持 2-64 位小写字母、数字、下划线和横线。'; return }
    if (!tenantForm.value.name) { tenantOpMsg.value = '租户名称不能为空。'; return }
  }
  tenantSaving.value = true
  try {
    if (tenantFormMode.value === 'create') {
      await createTenant({ id: tenantForm.value.id, name: tenantForm.value.name })
    } else {
      await updateTenant(tenantForm.value.id, { name: tenantForm.value.name, status: tenantForm.value.status })
    }
    tenantEditing.value = false
    await loadTenants()
  } catch (e) {
    tenantOpMsg.value = `保存失败：${parseApiError(e)}`
  } finally { tenantSaving.value = false }
}

// ─── Users ───
const allUsers = ref([])
const usersLoading = ref(false)
const userSearch = ref('')
const filterTenantId = ref('')
const filterRole = ref('')
const userPage = ref(1)
const userPageSize = 15

const filteredUsers = computed(() => {
  let list = allUsers.value
  if (filterTenantId.value) list = list.filter(u => u.tenant_id === filterTenantId.value)
  if (filterRole.value) list = list.filter(u => u.role === filterRole.value)
  if (userSearch.value) {
    const q = userSearch.value.toLowerCase()
    list = list.filter(u => (u.username || '').toLowerCase().includes(q) || (u.display_name || '').toLowerCase().includes(q))
  }
  return list
})
const userTotalPages = computed(() => Math.max(1, Math.ceil(filteredUsers.value.length / userPageSize)))
const pagedUsers = computed(() => {
  const start = (userPage.value - 1) * userPageSize
  return filteredUsers.value.slice(start, start + userPageSize)
})
watch([userSearch, filterTenantId, filterRole], () => { userPage.value = 1 })

const userEditing = ref(null)
const userFormMode = ref('edit')
const userSaving = ref(false)
const userOpMsg = ref('')
const userEditForm = ref({ role: 'member', display_name: '', new_password: '', tenant_id: 'default' })
const capOperator = ref(false)
const capSearcher = ref(false)

const tenantOptions = computed(() => {
  if (isSysAdmin.value && tenants.value.length) return tenants.value
  const tid = auth.auth.value?.tenant_id || 'default'
  const tname = auth.auth.value?.tenant_name || tid
  return [{ id: tid, name: tname }]
})

function getTenantLabel(tid) {
  const t = tenants.value.find(x => x.id === tid)
  return t ? (t.name || t.id) : (tid || 'default')
}

const userAvatarColors = ['bg-blue-500', 'bg-purple-500', 'bg-emerald-500', 'bg-amber-500', 'bg-rose-500', 'bg-cyan-500', 'bg-indigo-500']
function userAvatarColor(u) { return userAvatarColors[(u.id || 0) % userAvatarColors.length] }

function roleBadgeClass(u) {
  if (u.is_admin) return 'org-role-badge--purple'
  if (u.role === 'tenant_admin') return 'org-role-badge--blue'
  return 'org-role-badge--gray'
}

function capsToString() {
  const arr = []
  if (capOperator.value) arr.push('operator')
  if (capSearcher.value) arr.push('searcher')
  return arr.join(',')
}

function describeUserRole(user = {}) {
  const profile = buildAuthProfile({
    ...user,
    is_admin: Boolean(user?.is_admin ?? user?.isAdmin ?? false),
    role: user?.role || (user?.is_admin || user?.isAdmin ? 'admin' : 'member'),
    capabilities: user?.capabilities || '',
  })
  return profile.roleLabel || '普通成员'
}

function buildCapLabel(user) {
  const profile = buildAuthProfile({
    ...user,
    is_admin: Boolean(user?.is_admin ?? user?.isAdmin ?? false),
    role: user?.role || (user?.is_admin || user?.isAdmin ? 'admin' : 'member'),
    capabilities: user?.capabilities || '',
  })
  if (profile.isSysAdmin) return '平台治理'
  if (profile.isTenantAdmin) return '生产链 + 检索链 + 规则/放行'
  if (profile.isDualCapability) return '导入员 + 检录员'
  if (profile.hasOperator) return '导入员（生产链）'
  if (profile.hasSearcher) return '检录员（检索链）'
  return '普通成员'
}

function enrichUsers(rows) {
  return rows.map(row => ({
    ...row,
    tenant_id: row.tenant_id || row.tenantId || 'default',
    role_label: describeUserRole(row),
    capability_label: buildCapLabel(row),
  }))
}

async function loadUsers() {
  usersLoading.value = true
  try {
    const res = await listUsers({ page: 1, page_size: 500 })
    allUsers.value = enrichUsers(res.data?.items || (Array.isArray(res.data) ? res.data : []))
  } catch { allUsers.value = [] }
  finally { usersLoading.value = false }
}

function openCreateUser() {
  userFormMode.value = 'create'
  userEditForm.value = { role: 'member', display_name: '', new_password: '', tenant_id: tenantOptions.value[0]?.id || 'default' }
  capOperator.value = true
  capSearcher.value = false
  userOpMsg.value = ''
  userEditing.value = {}
}

function openEditUser(u) {
  userFormMode.value = 'edit'
  userEditing.value = u
  const caps = String(u.capabilities || '')
  capOperator.value = caps.includes('operator')
  capSearcher.value = caps.includes('searcher')
  userEditForm.value = {
    role: u.role || 'member',
    display_name: u.display_name || '',
    new_password: '',
    tenant_id: isSysAdmin.value ? (u.tenant_id || 'default') : (auth.auth.value?.tenant_id || 'default'),
  }
  userOpMsg.value = ''
}

async function saveUser() {
  userOpMsg.value = ''
  userSaving.value = true
  try {
    if (userFormMode.value === 'create') {
      // For now, redirect to registration flow or show hint
      userOpMsg.value = '请通过注册页面创建新用户，然后在"待审核"中审批。'
      userSaving.value = false
      return
    }
    const u = userEditing.value
    const currentTid = u.tenant_id || u.tenantId || 'default'
    const targetTid = userEditForm.value.tenant_id || 'default'
    await setUserRole(u.id, userEditForm.value.role, capsToString())
    await setDisplayName(u.id, userEditForm.value.display_name || null)
    if (isSysAdmin.value && targetTid !== currentTid) {
      await assignUserToTenant(targetTid, u.id)
    }
    if (userEditForm.value.new_password) {
      await resetUserPassword(u.id, userEditForm.value.new_password)
    }
    userEditing.value = null
    await loadUsers()
  } catch (e) {
    userOpMsg.value = `保存失败：${parseApiError(e)}`
  } finally { userSaving.value = false }
}

// ─── Pending ───
const pendingUsers = computed(() => auth.pendingUsers.value || [])
const pendingLoading = computed(() => auth.pendingLoading.value)

async function approve(userId) {
  await auth.approvePendingUser(userId)
  await Promise.all([auth.loadPendingUsers(), loadUsers()])
}
async function reject(userId) {
  await auth.rejectPendingUser(userId)
  await Promise.all([auth.loadPendingUsers(), loadUsers()])
}

// ─── Utils ───
function formatDate(v) { return formatDateTime(v) }

function parseApiError(error) {
  const detail = error?.response?.data?.detail
  if (Array.isArray(detail)) return detail.map(i => `${(i.loc || []).join('.')}: ${i.msg || '参数不合法'}`).join('；')
  if (typeof detail === 'string') return detail
  return error?.message || '未知错误'
}

// ─── Init ───
onMounted(async () => {
  await auth.refreshAuthStatus(true)
  await Promise.all([loadTenants(), loadUsers(), auth.loadPendingUsers()])
  if (!isSysAdmin.value) activeTab.value = 'users'
})
</script>

<style scoped>
/* ═══ Page Layout ═══ */
.org-page { display:flex;flex-direction:column;gap:20px;padding:24px;min-height:100%;animation:slideUp .3s ease-out }
@keyframes slideUp { from{opacity:0;transform:translateY(8px)} to{opacity:1;transform:translateY(0)} }

.org-header { display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap }
.org-title { font-size:22px;font-weight:800;color:var(--gov-text,#0f172a) }
.org-subtitle { margin-top:4px;font-size:13px;color:var(--gov-text-muted,#64748b) }
.org-header-actions { display:flex;gap:8px }

/* ═══ Buttons ═══ */
.org-btn { display:inline-flex;align-items:center;gap:6px;padding:8px 16px;border-radius:10px;font-size:13px;font-weight:600;cursor:pointer;transition:all .15s;border:none }
.org-btn--primary { background:var(--gov-primary,#2563eb);color:#fff }
.org-btn--primary:hover { background:#1d4ed8 }
.org-btn--primary:disabled { opacity:.5;cursor:not-allowed }
.org-btn--outline { background:#fff;color:var(--gov-text,#334155);border:1.5px solid var(--gov-border,#e2e8f0) }
.org-btn--outline:hover { background:#f8fafc;border-color:#cbd5e1 }
.org-btn--sm { padding:5px 12px;font-size:12px;border-radius:8px }
.org-btn--success { background:#059669;color:#fff }
.org-btn--success:hover { background:#047857 }
.org-btn--danger { background:#ef4444;color:#fff }
.org-btn--danger:hover { background:#dc2626 }
.org-btn-icon { width:15px;height:15px;flex-shrink:0 }

.org-icon-btn { width:32px;height:32px;border-radius:8px;display:flex;align-items:center;justify-content:center;border:none;background:transparent;cursor:pointer;color:#94a3b8;transition:all .15s }
.org-icon-btn:hover { background:#f1f5f9;color:#475569 }
.org-icon-btn svg { width:15px;height:15px }

.org-action-link { background:none;border:none;color:var(--gov-primary,#2563eb);font-size:12px;font-weight:600;cursor:pointer;padding:4px 8px;border-radius:6px;transition:background .1s }
.org-action-link:hover { background:rgba(37,99,235,.06) }

/* ═══ Tabs ═══ */
.org-tabs { display:flex;gap:4px;border-bottom:1.5px solid var(--gov-border,#e2e8f0);padding-bottom:0 }
.org-tab { display:flex;align-items:center;gap:6px;padding:10px 16px;border:none;background:none;font-size:13px;font-weight:600;color:#64748b;cursor:pointer;border-bottom:2.5px solid transparent;margin-bottom:-1.5px;transition:all .15s }
.org-tab:hover { color:#334155 }
.org-tab--active { color:var(--gov-primary,#2563eb);border-bottom-color:var(--gov-primary,#2563eb) }
.org-tab-icon { width:16px;height:16px }
.org-tab-count { background:#f1f5f9;color:#475569;font-size:11px;font-weight:700;padding:1px 7px;border-radius:10px;min-width:20px;text-align:center }
.org-tab--active .org-tab-count { background:rgba(37,99,235,.08);color:var(--gov-primary,#2563eb) }

/* ═══ Content ═══ */
.org-content { flex:1;display:flex;flex-direction:column;gap:16px }

/* ═══ Cards ═══ */
.org-card { background:#fff;border:1px solid var(--gov-border,#e2e8f0);border-radius:14px;overflow:hidden }
.org-card-header { display:flex;align-items:center;justify-content:space-between;padding:16px 20px;border-bottom:1px solid #f1f5f9 }
.org-card-title { display:flex;align-items:center;gap:8px;font-size:14px;font-weight:700;color:var(--gov-text,#0f172a) }
.org-card-badge { font-size:11px;font-weight:700;padding:2px 10px;border-radius:8px;background:#f1f5f9;color:#64748b }
.org-section-icon { width:18px;height:18px;color:#94a3b8 }

/* ═══ Tenant Grid ═══ */
.org-tenant-grid { display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px;padding:20px }
.org-tenant-card { border:1.5px solid #e2e8f0;border-radius:12px;padding:16px;cursor:pointer;transition:all .15s;background:#fff }
.org-tenant-card:hover { border-color:#cbd5e1;box-shadow:0 2px 12px rgba(0,0,0,.04) }
.org-tenant-card--selected { border-color:var(--gov-primary,#2563eb);background:rgba(37,99,235,.02);box-shadow:0 0 0 3px rgba(37,99,235,.08) }
.org-tenant-card-top { display:flex;align-items:center;gap:12px }
.org-tenant-avatar { width:40px;height:40px;border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:16px;font-weight:800;color:#fff;flex-shrink:0 }
.org-tenant-info { flex:1;min-width:0 }
.org-tenant-name { font-size:14px;font-weight:700;color:#0f172a;overflow:hidden;text-overflow:ellipsis;white-space:nowrap }
.org-tenant-id { font-size:11px;color:#94a3b8;font-family:monospace;margin-top:2px }
.org-tenant-card-bottom { display:flex;align-items:center;gap:8px;margin-top:14px;padding-top:12px;border-top:1px solid #f1f5f9 }
.org-tenant-stat { display:flex;align-items:baseline;gap:4px }
.org-tenant-stat-value { font-size:18px;font-weight:800;color:#0f172a }
.org-tenant-stat-label { font-size:11px;color:#94a3b8 }
.org-status-dot { width:7px;height:7px;border-radius:50%;flex-shrink:0;margin-left:auto }
.org-status-dot--green { background:#10b981 }
.org-status-dot--red { background:#ef4444 }
.org-tenant-status { font-size:11px;color:#64748b }
.org-tenant-time { font-size:10px;color:#94a3b8;margin-left:auto }

/* ═══ Users Table ═══ */
.org-filters { display:flex;gap:10px;flex-wrap:wrap;align-items:center }
.org-search-wrap { position:relative;flex:1;min-width:200px;max-width:320px }
.org-search-icon { position:absolute;left:12px;top:50%;transform:translateY(-50%);width:16px;height:16px;color:#94a3b8 }
.org-search-input { width:100%;padding:8px 12px 8px 36px;border:1.5px solid var(--gov-border,#e2e8f0);border-radius:10px;font-size:13px;background:#fff;outline:none;transition:border-color .15s }
.org-search-input:focus { border-color:var(--gov-primary,#2563eb) }
.org-filter-select { padding:8px 12px;border:1.5px solid var(--gov-border,#e2e8f0);border-radius:10px;font-size:13px;background:#fff;outline:none;color:var(--gov-text,#334155);cursor:pointer }

.org-user-table { padding:0 }
.org-user-thead { display:flex;align-items:center;gap:12px;padding:10px 20px;font-size:11px;font-weight:700;color:#94a3b8;text-transform:uppercase;letter-spacing:.04em;border-bottom:1px solid #f1f5f9 }
.org-user-row { display:flex;align-items:center;gap:12px;padding:12px 20px;border-bottom:1px solid #f8fafc;transition:background .1s }
.org-user-row:hover { background:#f8fafc }
.org-user-row:last-child { border-bottom:none }

.org-user-avatar { width:36px;height:36px;border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:800;color:#fff;flex-shrink:0 }
.org-avatar--amber { background:#f59e0b }
.org-user-name { font-size:13px;font-weight:600;color:#0f172a;overflow:hidden;text-overflow:ellipsis;white-space:nowrap }
.org-user-sub { font-size:11px;color:#94a3b8;margin-top:1px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap }

.org-tenant-tag { font-size:11px;font-weight:600;padding:2px 8px;border-radius:6px;background:#f1f5f9;color:#475569 }
.org-role-badge { font-size:11px;font-weight:700;padding:2px 8px;border-radius:6px }
.org-role-badge--purple { background:rgba(147,51,234,.08);color:#7c3aed }
.org-role-badge--blue { background:rgba(37,99,235,.08);color:#2563eb }
.org-role-badge--gray { background:#f1f5f9;color:#64748b }
.org-cap-text { font-size:12px;color:#64748b }

.org-status-pill { font-size:10px;font-weight:700;padding:2px 8px;border-radius:10px }
.org-status-pill--green { background:#ecfdf5;color:#059669 }
.org-status-pill--amber { background:#fffbeb;color:#d97706 }

/* ═══ Pagination ═══ */
.org-pagination { display:flex;align-items:center;justify-content:center;gap:12px;padding:12px 20px;border-top:1px solid #f1f5f9 }
.org-page-btn { width:32px;height:32px;border-radius:8px;border:1.5px solid #e2e8f0;background:#fff;cursor:pointer;font-size:13px;font-weight:600;color:#475569;display:flex;align-items:center;justify-content:center;transition:all .1s }
.org-page-btn:hover:not(:disabled) { background:#f1f5f9 }
.org-page-btn:disabled { opacity:.3;cursor:not-allowed }
.org-page-info { font-size:12px;color:#94a3b8;font-weight:600 }

/* ═══ Pending ═══ */
.org-pending-list { display:flex;flex-direction:column;gap:0 }
.org-pending-card { display:flex;align-items:center;justify-content:space-between;gap:16px;padding:14px 20px;border-bottom:1px solid #f8fafc }
.org-pending-card:last-child { border-bottom:none }
.org-pending-left { display:flex;align-items:center;gap:12px }
.org-pending-actions { display:flex;gap:6px }

/* ═══ Empty & Loading ═══ */
.org-empty { display:flex;flex-direction:column;align-items:center;justify-content:center;padding:48px 20px;text-align:center;color:#94a3b8;font-size:13px }
.org-empty-icon { width:40px;height:40px;margin-bottom:8px;color:#cbd5e1 }
.org-empty-hint { font-size:11px;color:#cbd5e1;margin-top:4px }
.org-loading { padding:20px }
.org-skeleton-row { display:flex;align-items:center;gap:12px;padding:8px 0 }
.org-skeleton { background:#f1f5f9;border-radius:6px;animation:pulse 1.5s ease-in-out infinite }
.org-skeleton--circle { width:36px;height:36px;border-radius:10px }
.org-skeleton--bar { height:12px }
@keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.4} }

/* ═══ Dialog ═══ */
.org-dialog { background:#fff;border-radius:16px;box-shadow:0 20px 60px rgba(0,0,0,.12);width:480px;max-width:calc(100vw - 40px);max-height:calc(100vh - 80px);display:flex;flex-direction:column;overflow:hidden }
.org-dialog--wide { width:560px }
.org-dialog-header { display:flex;align-items:center;justify-content:space-between;padding:20px 24px 16px;border-bottom:1px solid #f1f5f9 }
.org-dialog-header h3 { font-size:16px;font-weight:700;color:#0f172a }
.org-dialog-sub { font-size:12px;color:#94a3b8;margin-top:2px }
.org-dialog-close { width:32px;height:32px;border-radius:8px;border:none;background:transparent;font-size:20px;color:#94a3b8;cursor:pointer;display:flex;align-items:center;justify-content:center;transition:all .1s }
.org-dialog-close:hover { background:#f1f5f9;color:#475569 }
.org-dialog-body { padding:20px 24px;overflow-y:auto;flex:1 }
.org-dialog-footer { display:flex;justify-content:flex-end;gap:8px;padding:16px 24px;border-top:1px solid #f1f5f9 }

.org-field { margin-bottom:16px }
.org-field label { display:block;font-size:12px;font-weight:600;color:#64748b;margin-bottom:6px }
.org-field-grid { display:grid;grid-template-columns:1fr 1fr;gap:12px }
.org-input { width:100%;padding:9px 12px;border:1.5px solid #e2e8f0;border-radius:10px;font-size:13px;outline:none;transition:border-color .15s;background:#fff }
.org-input:focus { border-color:var(--gov-primary,#2563eb) }
.org-input--disabled { background:#f8fafc;color:#94a3b8 }
.org-hint { font-size:11px;color:#94a3b8;margin-top:4px }
.org-error { font-size:12px;color:#ef4444;background:#fef2f2;border:1px solid #fecaca;border-radius:8px;padding:8px 12px;margin-top:8px }

.org-caps-row { display:flex;gap:20px;padding:4px 0 }
.org-checkbox { display:inline-flex;align-items:center;gap:8px;font-size:13px;color:#334155;cursor:pointer }
.org-checkbox input { accent-color:var(--gov-primary,#2563eb);width:16px;height:16px }
</style>
