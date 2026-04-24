import { createRouter, createWebHistory } from 'vue-router'
import { useAuthState } from './composables/useAuthState.js'

import { hasAuthRole, roleBasedHome } from './utils/authz.js'

const LoginPage = () => import('./features/auth/LoginPage.vue')
const RegisterPage = () => import('./features/auth/RegisterPage.vue')
const ProfilePage = () => import('./features/profile/ProfilePage.vue')

const DashboardPage = () => import('./features/dashboard/DashboardPage.vue')
const AdminDashboardPage = () => import('./features/dashboard/AdminDashboardPage.vue')
const BatchListPage = () => import('./features/batches/BatchListPage.vue')
const BatchDetailPage = () => import('./features/batches/BatchDetailPage.vue')
const TaskListPage = () => import('./features/tasks/TaskListPage.vue')
const ReviewWorkbenchPage = () => import('./features/review/ReviewWorkbenchPage.vue')
const StructureReviewPage = () => import('./features/review/StructureReviewPage.vue')
const CatalogReviewPage = () => import('./features/review/CatalogReviewPage.vue')
const ArchiveListPage = () => import('./features/archives/ArchiveListPage.vue')
const ArchiveDetailPage = () => import('./features/archives/ArchiveDetailPage.vue')
const ReleasePage = () => import('./features/release/ReleasePage.vue')
const ReleaseConsolePage = () => import('./features/release/ReleaseConsolePage.vue')
const ReworkListPage = () => import('./features/rework/ReworkListPage.vue')
const OrgManagePage = () => import('./features/config/OrgManagePage.vue')
const AiAssistantPage = () => import('./features/ai/AiAssistantPage.vue')
const AuditPage = () => import('./features/audit/AuditPage.vue')
const DevDashboardPage = () => import('./features/dev/DevDashboardPage.vue')

const routes = [
  { path: '/', redirect: '/dashboard' },

  { path: '/login', name: 'Login', component: LoginPage, meta: { public: true, authLayout: true } },
  { path: '/register', name: 'Register', component: RegisterPage, meta: { public: true, authLayout: true } },

  { path: '/dashboard', name: 'Dashboard', component: DashboardPage, meta: { roles: ['tenant_admin', 'operator', 'searcher'] } },
  { path: '/admin/dashboard', name: 'AdminDashboard', component: AdminDashboardPage, meta: { roles: ['sys_admin'] } },
  { path: '/admin', redirect: '/config/org' },
  { path: '/batch-import', redirect: '/batches?create=1' },
  { path: '/storage', redirect: '/archives' },
  { path: '/search', redirect: '/archives' },

  { path: '/batches', name: 'BatchList', component: BatchListPage, meta: { roles: ['tenant_admin', 'operator'] } },
  { path: '/batches/new', name: 'BatchCreate', redirect: '/batches?create=1', meta: { roles: ['tenant_admin', 'operator'] } },
  { path: '/batches/:id', name: 'BatchDetail', component: BatchDetailPage, props: true, meta: { roles: ['tenant_admin', 'operator'] } },
  { path: '/batch-insights/:batchId', redirect: (to) => `/batches/${encodeURIComponent(String(to.params.batchId || ''))}` },

  { path: '/tasks', name: 'TaskList', component: TaskListPage, meta: { roles: ['tenant_admin', 'operator'] } },
  { path: '/review/:taskId', name: 'ReviewWorkbench', component: ReviewWorkbenchPage, props: true, meta: { reviewLayout: true, roles: ['tenant_admin', 'operator'] } },
  { path: '/review/structure/:taskId', name: 'StructureReview', component: StructureReviewPage, props: true, meta: { reviewLayout: true, roles: ['tenant_admin', 'operator'] } },
  { path: '/review/catalog/:taskId', name: 'CatalogReview', component: CatalogReviewPage, props: true, meta: { reviewLayout: true, roles: ['tenant_admin', 'operator'] } },
  { path: '/result/:taskId', redirect: (to) => ({ path: '/tasks', query: { task: String(to.params.taskId || '') } }) },

  { path: '/release', name: 'Release', component: ReleasePage, meta: { roles: ['tenant_admin'] } },
  { path: '/release/console/:taskId', name: 'ReleaseConsole', component: ReleaseConsolePage, props: true, meta: { reviewLayout: true, roles: ['tenant_admin'] } },
  { path: '/release/:taskId', name: 'ReleaseDetail', component: ReleasePage, props: true, meta: { roles: ['tenant_admin'] } },

  { path: '/rework', name: 'ReworkList', component: ReworkListPage, meta: { roles: ['tenant_admin'] } },
  { path: '/rework/my', name: 'ReworkMine', component: ReworkListPage, meta: { roles: ['tenant_admin', 'searcher'] } },

  { path: '/ai', name: 'AiAssistant', component: AiAssistantPage, meta: { roles: ['sys_admin', 'tenant_admin', 'operator', 'searcher'] } },

  { path: '/archives', name: 'ArchiveList', component: ArchiveListPage, meta: { roles: ['sys_admin', 'tenant_admin', 'searcher'] } },
  { path: '/archives/:id', name: 'ArchiveDetail', component: ArchiveDetailPage, props: true, meta: { roles: ['sys_admin', 'tenant_admin', 'searcher'] } },

  { path: '/audit', name: 'Audit', component: AuditPage, meta: { roles: ['tenant_admin'] } },

  { path: '/config/org', name: 'ConfigOrg', component: OrgManagePage, meta: { roles: ['sys_admin', 'tenant_admin'] } },
  { path: '/config/tenants', redirect: '/config/org' },
  { path: '/config/users', redirect: '/config/org' },
  { path: '/config/quotas', redirect: '/config/org' },
  { path: '/config/audit', name: 'ConfigAudit', component: AuditPage, meta: { roles: ['sys_admin'] } },

  { path: '/profile', name: 'Profile', component: ProfilePage, meta: { roles: ['sys_admin', 'tenant_admin', 'operator', 'searcher'] } },

  { path: '/dev/dashboard', name: 'DevDashboard', component: DevDashboardPage, meta: { public: true, standalone: true } },

  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

const authState = useAuthState()

router.beforeEach(async (to) => {
  if (to.meta?.public && to.meta?.standalone) return true

  const status = await authState.refreshAuthStatus()

  if (!status.enabled) {
    if (to.name === 'Login' || to.name === 'Register') return roleBasedHome(status)
    return true
  }

  if (!status.authenticated) {
    if (to.meta?.public) return true
    return { name: 'Login', query: { redirect: to.fullPath } }
  }

  if (to.name === 'Login' || to.name === 'Register') {
    return String(to.query?.redirect || roleBasedHome(status))
  }

  const expectedRoles = Array.isArray(to.meta?.roles) ? to.meta.roles : []
  if (expectedRoles.length > 0) {
    const passed = expectedRoles.some((r) => hasAuthRole(status, r))
    if (!passed) return roleBasedHome(status)
  }

  return true
})

export default router
