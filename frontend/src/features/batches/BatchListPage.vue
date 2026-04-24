<template>
  <AppShell>
    <div class="flex flex-1 flex-col gap-5 px-6 pt-6 pb-4 animate-slide-up">
      <!-- 页头 -->
      <div class="flex items-center justify-between gap-3">
        <div>
          <h1 class="text-[22px] font-bold text-[var(--gov-text)]">批次管理</h1>
          <p class="mt-1 text-[13px] text-[var(--gov-text-muted)]">管理和监控所有批次的处理状态与进度。</p>
        </div>
        <div class="flex items-center gap-2">
          <span v-if="refreshStatusText" class="hidden text-[10px] text-[var(--gov-text-muted)] md:inline">{{ refreshStatusText }}</span>
          <button
            @click="handleManualRefresh"
            class="inline-flex items-center gap-1.5 rounded-lg border border-[var(--gov-border)] bg-white px-3 py-1.5 text-xs font-medium text-[var(--gov-text-muted)] transition hover:bg-slate-50 hover:border-[var(--gov-border-strong)]"
          >
            <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M16.023 9.348h4.992v-.001M2.985 19.644v-4.992m0 0h4.992m-4.993 0l3.181 3.183a8.25 8.25 0 0013.803-3.7M4.031 9.865a8.25 8.25 0 0113.803-3.7l3.181 3.182m0-4.991v4.99"/>
            </svg>
            刷新
          </button>
          <button
            v-if="canCreate"
            @click="openCreateModal"
            class="gov-btn px-3 py-1.5 text-xs"
          >
            <svg class="mr-1 h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
            </svg>
            新建批次
          </button>
        </div>
      </div>

      <!-- 数据表格 -->
      <DataTable
        :columns="columns"
        :rows="batches"
        :total="total"
        :page="page"
        :page-size="pageSize"
        :loading="loading"
        row-key="batch_id"
        clickable
        @row-click="handleRowClick"
        @page-change="handlePageChange"
      >
        <!-- 过滤器 -->
        <template #filters>
          <div class="flex gap-3 flex-wrap">
            <select
              v-if="isSysAdmin"
              v-model="filterTenant"
              @change="loadData"
              class="gov-select text-sm"
            >
              <option value="">全部租户</option>
              <option v-for="t in allTenants" :key="t.id" :value="t.id">{{ t.name }}</option>
            </select>
            <select
              v-model="filterStatus"
              @change="loadData"
              class="gov-select text-sm"
            >
              <option value="">全部状态</option>
              <option value="draft">草稿</option>
              <option value="processing">处理中</option>
              <option value="review_required">待审核</option>
              <option value="done">已完成</option>
              <option value="failed">失败</option>
            </select>
            <select
              v-model="filterCreator"
              @change="loadData"
              class="gov-select text-sm"
            >
              <option value="">全部创建人</option>
              <option v-for="name in creatorOptions" :key="name" :value="name">{{ name }}</option>
            </select>
            <select
              v-model="filterAssignee"
              @change="loadData"
              class="gov-select text-sm"
            >
              <option value="">全部执行人</option>
              <option v-for="name in assigneeOptions" :key="name" :value="name">{{ name }}</option>
            </select>
            <input
              v-model="filterDateFrom"
              type="date"
              @change="loadData"
              class="gov-filter-input text-sm"
              placeholder="开始日期"
            />
            <input
              v-model="filterDateTo"
              type="date"
              @change="loadData"
              class="gov-filter-input text-sm"
              placeholder="结束日期"
            />
            <button @click="resetFilters" class="text-sm text-[var(--gov-text-muted)] hover:text-[var(--gov-text)] px-2">
              重置
            </button>
          </div>
        </template>

        <!-- 状态列 -->
        <template #cell-status="{ value }">
          <StatusBadge :status="value" />
        </template>

        <!-- 所属租户列（仅系统管理员） -->
        <template #cell-tenant_name="{ value }">
          <span class="text-sm text-[var(--gov-text)]">{{ value || '-' }}</span>
        </template>

        <!-- 文件数量列 -->
        <template #cell-file_count="{ value }">
          <span class="font-mono text-sm">{{ value ?? 0 }}</span>
        </template>

        <!-- 进度列 -->
        <template #cell-progress="{ row }">
          <div class="flex items-center gap-2">
            <div class="flex-1 bg-slate-100 rounded-full h-1.5 min-w-[60px]">
              <div
                class="bg-blue-500 h-1.5 rounded-full transition-all"
                :style="{ width: `${getProgress(row)}%` }"
              ></div>
            </div>
            <span class="text-xs text-[var(--gov-text-muted)] w-8 text-right">{{ getProgress(row) }}%</span>
          </div>
        </template>

        <!-- 来源列 -->
        <template #cell-origin="{ row }">
          <span v-if="isMyBatch(row)" class="inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium bg-blue-50 text-blue-600 border border-blue-200">我导入</span>
          <span v-else class="inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium bg-amber-50 text-amber-600 border border-amber-200">被分配</span>
        </template>

        <!-- 创建人列 -->
        <template #cell-created_by_col="{ row }">
          <span class="text-sm text-[var(--gov-text)]">{{ row.created_by || '-' }}</span>
        </template>

        <!-- 已分配列 -->
        <template #cell-assigned_to="{ row }">
          <div v-if="row.assignments && row.assignments.length" class="flex flex-wrap gap-1">
            <span v-for="a in row.assignments" :key="a.id"
              class="inline-flex items-center gap-1 rounded bg-blue-50 px-1.5 py-0.5 text-[11px] text-blue-700">
              {{ a.operator_name }}
              <button v-if="canAssignUser"
                @click.stop="handleRemoveAssignment(row.batch_id, a.id)"
                class="text-blue-400 hover:text-red-500 ml-0.5" title="撤销分配">×</button>
            </span>
          </div>
          <span v-else class="text-xs text-slate-400">未分配</span>
        </template>

        <!-- 创建时间列 -->
        <template #cell-created_at="{ value }">
          <span class="text-sm text-[var(--gov-text-muted)]">{{ formatDate(value) }}</span>
        </template>

        <!-- 操作列 -->
        <template #actions="{ row }">
          <div class="flex gap-2">
            <button
              @click.stop="handleViewDetail(row)"
              class="text-xs text-[var(--gov-primary)] hover:underline"
            >
              详情
            </button>
            <button
              v-if="canStartWorkflow(row)"
              @click.stop="handleStartWorkflow(row)"
              class="text-xs text-green-600 hover:underline"
            >
              启动
            </button>
            <button
              v-if="canAssign(row)"
              @click.stop="handleAssign(row)"
              class="text-xs text-amber-600 hover:underline"
            >
              分配
            </button>
            <button
              v-if="canDeleteBatch(row)"
              @click.stop="handleDeleteBatch(row)"
              class="text-xs text-red-500 hover:underline"
            >
              删除
            </button>
          </div>
        </template>
      </DataTable>

      <div v-if="loadError" class="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
        {{ loadError }}
      </div>

      <div v-if="opMsg" class="rounded-lg border p-3 text-sm" :class="opMsg.ok ? 'border-green-200 bg-green-50 text-green-700' : 'border-red-200 bg-red-50 text-red-700'">
        {{ opMsg.text }}
      </div>
    </div>

    <!-- 批次详情抽屉 -->
    <DetailDrawer v-model="drawerVisible" :title="`批次详情：${selectedBatch?.batch_id}`" width="520px">
      <div v-if="selectedBatch" class="space-y-4">
        <!-- 基本信息 -->
        <div class="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
          <div>
            <p class="text-xs text-[var(--gov-text-muted)]">批次ID</p>
            <p class="mt-0.5 font-mono text-[var(--gov-text)]">{{ selectedBatch.batch_id || '-' }}</p>
          </div>
          <div>
            <p class="text-xs text-[var(--gov-text-muted)]">状态</p>
            <div class="mt-0.5"><StatusBadge :status="selectedBatch.status" /></div>
          </div>
          <div v-if="isSysAdmin">
            <p class="text-xs text-[var(--gov-text-muted)]">所属租户</p>
            <p class="mt-0.5 text-[var(--gov-text)]">{{ selectedBatch.tenant_name || selectedBatch.tenant_id || '-' }}</p>
          </div>
          <div>
            <p class="text-xs text-[var(--gov-text-muted)]">创建人</p>
            <p class="mt-0.5 text-[var(--gov-text)]">{{ selectedBatch.created_by ?? '-' }}</p>
          </div>
          <div>
            <p class="text-xs text-[var(--gov-text-muted)]">文件数量</p>
            <p class="mt-0.5 text-[var(--gov-text)]">{{ selectedBatch.file_count ?? 0 }}</p>
          </div>
          <div>
            <p class="text-xs text-[var(--gov-text-muted)]">策略版本</p>
            <p class="mt-0.5 text-[var(--gov-text)]">{{ selectedBatch.policy_snapshot_version ?? '默认' }}</p>
          </div>
          <div>
            <p class="text-xs text-[var(--gov-text-muted)]">创建时间</p>
            <p class="mt-0.5 text-[var(--gov-text)]">{{ formatDate(selectedBatch.created_at) }}</p>
          </div>
          <div>
            <p class="text-xs text-[var(--gov-text-muted)]">更新时间</p>
            <p class="mt-0.5 text-[var(--gov-text)]">{{ formatDate(selectedBatch.updated_at) }}</p>
          </div>
        </div>

        <!-- 数据进度 -->
        <div class="rounded-lg border border-[var(--gov-border)] bg-[var(--gov-surface-muted)] p-3 space-y-2">
          <p class="text-xs font-medium text-[var(--gov-text-muted)]">处理进度</p>
          <div class="flex items-center gap-3">
            <div class="flex-1 bg-slate-100 rounded-full h-1.5 min-w-[60px]">
              <div
                class="bg-blue-500 h-1.5 rounded-full transition-all"
                :style="{ width: `${getProgress(selectedBatch)}%` }"
              ></div>
            </div>
            <span class="w-10 text-right font-mono text-sm text-[var(--gov-text-muted)]">{{ getProgress(selectedBatch) }}%</span>
          </div>
          <p v-if="getProgressSummary(selectedBatch)" class="text-xs text-[var(--gov-text-muted)]">
            {{ getProgressSummary(selectedBatch) }}
          </p>
          <div class="grid grid-cols-3 gap-2 pt-1">
            <div class="text-center rounded bg-white/60 py-1.5">
              <p class="text-base font-semibold text-[var(--gov-text)]">{{ selectedBatch.total_docs ?? 0 }}</p>
              <p class="text-[10px] text-[var(--gov-text-muted)]">总文档</p>
            </div>
            <div class="text-center rounded bg-white/60 py-1.5">
              <p class="text-base font-semibold text-green-600">{{ selectedBatch.done_docs ?? 0 }}</p>
              <p class="text-[10px] text-[var(--gov-text-muted)]">已完成</p>
            </div>
            <div class="text-center rounded bg-white/60 py-1.5">
              <p class="text-base font-semibold text-amber-600">{{ selectedBatch.review_pending ?? 0 }}</p>
              <p class="text-[10px] text-[var(--gov-text-muted)]">待审核</p>
            </div>
          </div>
        </div>

        <!-- 分配情况 -->
        <div v-if="canAssignUser" class="rounded-lg border border-[var(--gov-border)] p-3 space-y-2">
          <p class="text-xs font-medium text-[var(--gov-text-muted)]">分配情况</p>
          <div v-if="selectedBatch.assignments && selectedBatch.assignments.length" class="flex flex-wrap gap-1.5">
            <span v-for="a in selectedBatch.assignments" :key="a.id"
              class="inline-flex items-center gap-1 rounded-md bg-blue-50 border border-blue-100 px-2 py-0.5 text-xs text-blue-700">
              {{ a.operator_name }}
              <button v-if="isTenantAdmin"
                @click="handleRemoveAssignment(selectedBatch.batch_id, a.id)"
                class="text-blue-400 hover:text-red-500 ml-0.5" title="撤销分配">×</button>
            </span>
          </div>
          <p v-else class="text-xs text-slate-400">暂未分配操作员</p>
        </div>

        <!-- 工作流进度 -->
        <div v-if="selectedBatch.workflow_stages?.length">
          <p class="text-xs font-medium text-[var(--gov-text-muted)] mb-2">工作流阶段</p>
          <div class="space-y-1.5">
            <div
              v-for="stage in selectedBatch.workflow_stages"
              :key="stage.name"
              class="flex items-center gap-2.5 text-sm"
            >
              <span
                class="w-2 h-2 rounded-full flex-shrink-0"
                :class="{
                  'bg-green-500': stage.status === 'done',
                  'bg-blue-500 animate-pulse': stage.status === 'processing',
                  'bg-amber-400': stage.status === 'pending',
                  'bg-red-500': stage.status === 'failed',
                  'bg-gray-300': !stage.status
                }"
              ></span>
              <span class="text-[var(--gov-text)]">{{ stage.label }}</span>
              <span class="ml-auto text-[var(--gov-text-muted)]">{{ stage.count ?? '' }}</span>
            </div>
          </div>
        </div>
      </div>

      <template #footer>
        <div class="flex gap-2">
        <button
          @click="router.push(`/batches/${selectedBatch?.batch_id}`)"
          class="gov-btn text-sm"
        >
          进入批次
        </button>
        <button
          v-if="canStartWorkflow(selectedBatch)"
          @click="handleStartWorkflow(selectedBatch)"
          class="px-4 py-2 border border-green-500 text-green-600 text-sm rounded-lg hover:bg-green-50 transition-all"
        >
          启动工作流
        </button>
        <button @click="drawerVisible = false" class="px-4 py-2 border border-[var(--gov-border)] text-sm rounded-lg text-[var(--gov-text-muted)] hover:bg-slate-50 transition-all">
          关闭
        </button>
        </div>
      </template>
    </DetailDrawer>

    <!-- 新建批次模态框 -->
    <div v-if="showCreateModal" class="gov-modal-backdrop">
      <div class="gov-modal-panel w-[520px] p-6 rounded-xl">
        <h3 class="text-base font-semibold text-[var(--gov-text)] mb-4">新建批次</h3>
        <div class="space-y-4">
          <div>
            <label class="text-sm text-[var(--gov-text-muted)] block mb-1">批次名称（可选）</label>
            <input
              v-model="createForm.name"
              type="text"
              class="w-full gov-filter-input text-sm"
              placeholder="批次名称，留空则自动生成"
            />
          </div>
          <div>
            <label class="text-sm text-[var(--gov-text-muted)] block mb-1">策略版本</label>
            <select v-model="createForm.policy_snapshot_id" class="w-full gov-select text-sm">
              <option value="">使用最新策略</option>
              <option v-for="p in policySnapshots" :key="p.id" :value="p.id">{{ p.version }} — {{ formatDate(p.created_at) }}</option>
            </select>
          </div>

          <!-- 提取字段配置 -->
          <div>
            <div class="flex items-center justify-between mb-2">
              <label class="text-sm text-[var(--gov-text-muted)]">
                提取字段
                <span class="text-[11px] text-slate-400 ml-1">（不选则使用全部默认字段）</span>
              </label>
              <button
                type="button"
                @click="showFieldPicker = !showFieldPicker"
                class="text-[12px] text-[var(--gov-primary)] hover:underline"
              >
                {{ showFieldPicker ? '收起' : '自定义' }}
              </button>
            </div>

            <Transition name="field-slide">
              <div v-if="showFieldPicker" class="rounded-lg border border-[var(--gov-border)] bg-slate-50/60 p-3 space-y-3">
                <!-- 默认字段复选框 -->
                <div>
                  <p class="text-[11px] font-medium text-slate-500 mb-2">默认字段</p>
                  <div class="flex flex-wrap gap-2">
                    <label
                      v-for="f in DEFAULT_ARCHIVE_FIELDS"
                      :key="f.key"
                      class="field-chip"
                      :class="{ active: createForm.selectedFields.includes(f.key) }"
                    >
                      <input
                        type="checkbox"
                        :value="f.key"
                        v-model="createForm.selectedFields"
                        class="hidden"
                      />
                      <svg v-if="createForm.selectedFields.includes(f.key)" class="h-3 w-3 flex-shrink-0" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5"/></svg>
                      {{ f.label }}
                    </label>
                  </div>
                </div>

                <!-- 自定义字段 -->
                <div>
                  <p class="text-[11px] font-medium text-slate-500 mb-2">自定义字段</p>
                  <div class="flex flex-wrap gap-2 mb-2" v-if="createForm.customFields.length">
                    <span
                      v-for="(cf, ci) in createForm.customFields"
                      :key="ci"
                      class="field-chip active group"
                    >
                      {{ cf }}
                      <button
                        type="button"
                        @click="createForm.customFields.splice(ci, 1)"
                        class="ml-0.5 text-blue-400 hover:text-red-500 transition-colors"
                      >
                        <svg class="h-3 w-3" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
                      </button>
                    </span>
                  </div>
                  <div class="flex gap-2">
                    <input
                      v-model.trim="newCustomField"
                      type="text"
                      class="flex-1 gov-filter-input text-sm"
                      placeholder="输入自定义字段名，如：保管期限"
                      @keydown.enter.prevent="addCustomField"
                    />
                    <button
                      type="button"
                      @click="addCustomField"
                      :disabled="!newCustomField.trim()"
                      class="px-3 py-1.5 rounded-lg bg-[var(--gov-primary)] text-white text-xs font-medium disabled:opacity-40 hover:opacity-90 transition-all"
                    >
                      添加
                    </button>
                  </div>
                </div>

                <!-- 快捷操作 -->
                <div class="flex items-center gap-3 pt-1 border-t border-[var(--gov-border)]">
                  <button type="button" @click="selectAllFields" class="text-[11px] text-[var(--gov-primary)] hover:underline">全选</button>
                  <button type="button" @click="deselectAllFields" class="text-[11px] text-slate-400 hover:underline">清空</button>
                  <span class="text-[10px] text-slate-400 ml-auto">
                    已选 {{ createForm.selectedFields.length + createForm.customFields.length }} 个字段
                  </span>
                </div>
              </div>
            </Transition>

            <!-- 已选字段预览（收起时显示） -->
            <div v-if="!showFieldPicker && hasCustomFieldConfig" class="mt-1.5 flex flex-wrap gap-1">
              <span
                v-for="f in activeFieldLabels"
                :key="f"
                class="inline-block rounded bg-blue-50 px-2 py-0.5 text-[11px] text-blue-600"
              >{{ f }}</span>
            </div>
          </div>

          <div>
            <label class="text-sm text-[var(--gov-text-muted)] block mb-1">备注</label>
            <textarea
              v-model="createForm.notes"
              class="w-full gov-filter-input text-sm resize-none"
              rows="2"
              placeholder="批次备注信息"
            ></textarea>
          </div>
        </div>
        <div class="flex justify-end gap-2 mt-5">
          <button @click="closeCreateModal" class="px-4 py-2 border border-[var(--gov-border)] text-sm rounded-lg text-[var(--gov-text-muted)] hover:bg-slate-50 transition-all">取消</button>
          <button @click="submitCreate" :disabled="creating" class="gov-btn text-sm disabled:opacity-50">
            {{ creating ? '创建中...' : '创建批次' }}
          </button>
        </div>
      </div>
    </div>

    <!-- 分配操作员模态框 -->
    <div v-if="showAssignModal" class="gov-modal-backdrop">
      <div class="gov-modal-panel w-[420px] p-6 rounded-lg">
        <h3 class="text-base font-semibold text-[var(--gov-text)] mb-1">分配批次</h3>
        <p class="text-xs text-[var(--gov-text-muted)] mb-4">将批次 <span class="font-mono font-medium">{{ assigningBatch?.batch_id }}</span> 分配给操作员</p>
        <div class="space-y-3">
          <div>
            <label class="text-sm text-[var(--gov-text-muted)] block mb-1">选择操作员</label>
            <select v-model="selectedOperatorId" class="w-full gov-select text-sm">
              <option :value="null" disabled>请选择操作员</option>
              <option v-for="op in tenantOperators" :key="op.id" :value="op.id">
                {{ op.display_name || op.username }} ({{ op.role === 'tenant_admin' ? '租户管理员' : '操作员' }})
              </option>
            </select>
          </div>
          <div>
            <label class="text-sm text-[var(--gov-text-muted)] block mb-1">备注（可选）</label>
            <input v-model="assignNote" type="text" class="w-full gov-filter-input text-sm" placeholder="分配说明" />
          </div>
        </div>
        <div class="flex justify-end gap-2 mt-5">
          <button @click="showAssignModal = false" class="px-4 py-2 border border-[var(--gov-border)] text-sm rounded-lg text-[var(--gov-text-muted)] hover:bg-slate-50 transition-all">取消</button>
          <button @click="submitAssign" :disabled="assigning || !selectedOperatorId" class="gov-btn text-sm disabled:opacity-50">
            {{ assigning ? '分配中...' : '确认分配' }}
          </button>
        </div>
      </div>
    </div>
  </AppShell>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthState } from '@/composables/useAuthState'
import AppShell from '@/layouts/AppShell.vue'
import DataTable from '@/shared/components/DataTable.vue'
import StatusBadge from '@/shared/components/StatusBadge.vue'
import DetailDrawer from '@/shared/components/DetailDrawer.vue'
import {
  formatRefreshTime,
  getBatchProgressPercent,
  getBatchProgressSummary,
  isBatchAutoRefreshable,
} from '@/features/batches/progress'
import {
  listBatches,
  createBatch,
  deleteBatch,
  startBatchWorkflow,
  listPolicySnapshots,
  assignBatchToOperator,
  removeBatchAssignment,
  listTenantOperators,
  listAllTenants,
} from '@/api/archive'
import { formatDateTime } from '@/utils/datetime'

const router = useRouter()
const route = useRoute()
const { authProfile, auth } = useAuthState()

function isMyBatch(row) {
  const myName = auth.value.display_name || auth.value.username
  return myName && row?.created_by === myName
}

// 权限
const isSysAdmin = computed(() => authProfile.value.isSysAdmin)
const isTenantAdmin = computed(() => authProfile.value.isTenantAdmin)
// 系统管理员不能导入批次，只有租户管理员和操作员可以
const canCreate = computed(() => !isSysAdmin.value && authProfile.value.hasOperator)
const canAssignUser = computed(() => isSysAdmin.value || isTenantAdmin.value)

// 列表状态
const batches = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const loading = ref(false)

// 过滤条件
const filterStatus = ref('')
const filterDateFrom = ref('')
const filterDateTo = ref('')
const filterTenant = ref('')
const filterCreator = ref('')
const filterAssignee = ref('')
const allTenants = ref([])
const allBatchesCache = ref([])

// 抽屉
const drawerVisible = ref(false)
const selectedBatch = ref(null)

// 创建模态框
const showCreateModal = ref(false)
const creating = ref(false)
const policySnapshots = ref([])
const createForm = ref({
  name: '',
  policy_snapshot_id: '',
  notes: '',
  selectedFields: [],
  customFields: [],
})
const showFieldPicker = ref(false)
const newCustomField = ref('')

const DEFAULT_ARCHIVE_FIELDS = [
  { key: 'archive_no', label: '档号' },
  { key: 'doc_no', label: '文号' },
  { key: 'responsible', label: '责任者' },
  { key: 'title', label: '题名' },
  { key: 'date', label: '日期' },
  { key: 'pages', label: '页数' },
  { key: 'classification', label: '密级' },
  { key: 'remarks', label: '备注' },
]

const hasCustomFieldConfig = computed(() => {
  const allDefault = DEFAULT_ARCHIVE_FIELDS.map(f => f.key)
  const selected = createForm.value.selectedFields
  const hasCustom = createForm.value.customFields.length > 0
  const hasPartialDefault = selected.length > 0 && selected.length < allDefault.length
  return hasCustom || hasPartialDefault
})

const activeFieldLabels = computed(() => {
  const labels = []
  for (const f of DEFAULT_ARCHIVE_FIELDS) {
    if (createForm.value.selectedFields.includes(f.key)) labels.push(f.label)
  }
  for (const cf of createForm.value.customFields) {
    labels.push(cf)
  }
  return labels
})

function addCustomField() {
  const name = newCustomField.value.trim()
  if (!name) return
  if (createForm.value.customFields.includes(name)) return
  if (DEFAULT_ARCHIVE_FIELDS.some(f => f.label === name)) return
  createForm.value.customFields.push(name)
  newCustomField.value = ''
}

function selectAllFields() {
  createForm.value.selectedFields = DEFAULT_ARCHIVE_FIELDS.map(f => f.key)
}

function deselectAllFields() {
  createForm.value.selectedFields = []
  createForm.value.customFields = []
}

const loadError = ref('')
const opMsg = ref(null)
const lastRefreshedAt = ref(null)

const AUTO_REFRESH_MS = 15000
let listAutoRefreshTimer = null
let loadInFlight = false

const columns = computed(() => {
  const base = [
    { key: 'batch_id', label: '批次ID', width: '200px' },
  ]
  if (isSysAdmin.value) {
    base.push({ key: 'tenant_name', label: '所属租户' })
  }
  base.push(
    { key: 'file_count', label: '文件数' },
    { key: 'status', label: '状态' },
    { key: 'progress', label: '进度' },
  )
  if (!isTenantAdmin.value) {
    base.push({ key: 'origin', label: '来源', width: '80px' })
  }
  base.push(
    { key: 'created_by_col', label: '创建人' },
  )
  if (canAssignUser.value) {
    base.push({ key: 'assigned_to', label: '已分配' })
  }
  base.push({ key: 'created_at', label: '创建时间' })
  return base
})

// 分配模态框
const showAssignModal = ref(false)
const assigningBatch = ref(null)
const tenantOperators = ref([])
const selectedOperatorId = ref(null)
const assignNote = ref('')
const assigning = ref(false)

const hasActiveBatches = computed(() => batches.value.some((batch) => isBatchAutoRefreshable(batch)))
const refreshStatusText = computed(() => {
  const stamp = formatRefreshTime(lastRefreshedAt.value)
  if (hasActiveBatches.value) {
    return stamp ? `${stamp} 更新 · 在途批次每15s自动刷新` : '在途批次每15s自动刷新'
  }
  return stamp ? `${stamp} 更新` : ''
})

function syncSelectedBatch(nextRows) {
  if (!selectedBatch.value?.batch_id) return
  const nextSelected = nextRows.find((row) => row.batch_id === selectedBatch.value.batch_id)
  if (nextSelected) {
    selectedBatch.value = nextSelected
  }
}

function startAutoRefresh() {
  stopAutoRefresh()
  if (!hasActiveBatches.value) return
  listAutoRefreshTimer = window.setInterval(() => {
    if (!document.hidden) {
      loadData({ silent: true })
    }
  }, AUTO_REFRESH_MS)
}

function stopAutoRefresh() {
  if (listAutoRefreshTimer) {
    window.clearInterval(listAutoRefreshTimer)
    listAutoRefreshTimer = null
  }
}

async function loadData(options = {}) {
  if (loadInFlight) return
  loadInFlight = true
  if (!options.silent) {
    loading.value = true
  }
  loadError.value = ''
  try {
    const hasLocalFilter = !!(filterCreator.value || filterAssignee.value)
    const params = {
      page: hasLocalFilter ? 1 : page.value,
      page_size: hasLocalFilter ? 500 : pageSize.value,
      status: filterStatus.value || undefined,
      date_from: filterDateFrom.value || undefined,
      date_to: filterDateTo.value || undefined,
      tenant: (isSysAdmin.value && filterTenant.value) ? filterTenant.value : undefined,
    }
    const res = await listBatches(params)
    let items = res.data?.items ?? res.data ?? []

    // Cache for dropdown options
    if (!options.silent) {
      allBatchesCache.value = items
    }

    // Apply local creator/assignee filters
    if (filterCreator.value) {
      items = items.filter(b => b.created_by === filterCreator.value)
    }
    if (filterAssignee.value) {
      items = items.filter(b => (b.assignments || []).some(a => a.operator_name === filterAssignee.value))
    }

    if (hasLocalFilter) {
      total.value = items.length
      const start = (page.value - 1) * pageSize.value
      batches.value = items.slice(start, start + pageSize.value)
    } else {
      batches.value = items
      total.value = res.data?.total ?? batches.value.length
    }
    syncSelectedBatch(batches.value)
    lastRefreshedAt.value = new Date()
  } catch (e) {
    console.error('加载批次失败', e)
    loadError.value = e?.response?.status === 401 ? '认证已失效，请重新登录。' : '加载批次列表失败，请稍后重试。'
  } finally {
    if (!options.silent) {
      loading.value = false
    }
    loadInFlight = false
  }
}

const creatorOptions = computed(() => {
  const names = new Set()
  for (const b of allBatchesCache.value) {
    if (b.created_by) names.add(b.created_by)
  }
  return [...names].sort()
})

const assigneeOptions = computed(() => {
  const names = new Set()
  for (const b of allBatchesCache.value) {
    const assigns = b.assignments || []
    for (const a of assigns) {
      if (a.operator_name) names.add(a.operator_name)
    }
  }
  return [...names].sort()
})

function resetFilters() {
  filterStatus.value = ''
  filterDateFrom.value = ''
  filterDateTo.value = ''
  filterTenant.value = ''
  filterCreator.value = ''
  filterAssignee.value = ''
  page.value = 1
  loadData()
}

function handlePageChange(p) {
  page.value = p
  loadData()
}

function handleRowClick(row) {
  router.push(`/batches/${row.batch_id}`)
}

function handleViewDetail(row) {
  selectedBatch.value = row
  drawerVisible.value = true
}

function getProgress(row) {
  return getBatchProgressPercent(row)
}

function getProgressSummary(row) {
  return getBatchProgressSummary(row)
}

async function handleManualRefresh() {
  await loadData()
}

function canStartWorkflow(row) {
  if (!row) return false
  return canCreate.value && row.status === 'draft' && Number(row.file_count || 0) > 0
}

function canAssign(row) {
  // 管理员可以在任何非完成状态下分配批次
  return canAssignUser.value && !['done', 'archived', 'failed'].includes(row?.status)
}

async function handleAssign(row) {
  assigningBatch.value = row
  assignNote.value = ''
  selectedOperatorId.value = null
  showAssignModal.value = true
  try {
    const res = await listTenantOperators()
    tenantOperators.value = res.data?.items ?? []
  } catch (e) {
    console.error('加载操作员列表失败', e)
    tenantOperators.value = []
  }
}

async function submitAssign() {
  if (!assigningBatch.value || !selectedOperatorId.value) return
  assigning.value = true
  try {
    await assignBatchToOperator(assigningBatch.value.batch_id, selectedOperatorId.value, assignNote.value || undefined)
    opMsg.value = { ok: true, text: '批次分配成功' }
    showAssignModal.value = false
    await loadData()
  } catch (e) {
    console.error('分配失败', e)
    opMsg.value = { ok: false, text: '分配失败：' + (e?.response?.data?.detail || e.message || '未知错误') }
  } finally {
    assigning.value = false
  }
}

async function handleRemoveAssignment(batchId, assignmentId) {
  try {
    await removeBatchAssignment(batchId, assignmentId)
    opMsg.value = { ok: true, text: '已撤销分配' }
    await loadData()
  } catch (e) {
    console.error('撤销分配失败', e)
    opMsg.value = { ok: false, text: '撤销分配失败：' + (e?.response?.data?.detail || e.message || '未知错误') }
  }
}

function canDeleteBatch(row) {
  if (!row) return false
  if (isSysAdmin.value || isTenantAdmin.value) return true
  return canCreate.value && ['pending', 'draft', 'created'].includes(row.status)
}

async function handleDeleteBatch(row) {
  if (!row) return
  const confirmed = window.confirm(`确定删除批次 ${row.batch_id} 吗？\n\n该操作将删除批次及其所有关联数据（文件、任务、档案记录等），不可恢复！`)
  if (!confirmed) return
  opMsg.value = null
  try {
    await deleteBatch(row.batch_id)
    opMsg.value = { ok: true, text: `批次 ${row.batch_id} 已删除` }
    if (selectedBatch.value?.batch_id === row.batch_id) {
      drawerVisible.value = false
      selectedBatch.value = null
    }
    await loadData()
  } catch (e) {
    console.error('删除批次失败', e)
    opMsg.value = { ok: false, text: '删除批次失败：' + (e?.response?.data?.detail || e.message || '未知错误') }
  }
}

async function handleStartWorkflow(row) {
  if (!row) return
  opMsg.value = null
  try {
    await startBatchWorkflow(row.batch_id)
    opMsg.value = { ok: true, text: '工作流已启动' }
    await loadData()
    drawerVisible.value = false
  } catch (e) {
    console.error('启动工作流失败', e)
    opMsg.value = { ok: false, text: '启动工作流失败：' + (e?.response?.data?.detail || e.message || '未知错误') }
  }
}

function openCreateModal() {
  showCreateModal.value = true
  if (route.query.create !== '1') {
    router.replace({ query: { ...route.query, create: '1' } }).catch(() => {})
  }
}

function closeCreateModal() {
  showCreateModal.value = false
  if (route.query.create) {
    const query = { ...route.query }
    delete query.create
    router.replace({ query }).catch(() => {})
  }
}

async function submitCreate() {
  creating.value = true
  try {
    const payload = {
      name: createForm.value.name || undefined,
      policy_snapshot_id: createForm.value.policy_snapshot_id || undefined,
      notes: createForm.value.notes || undefined,
    }
    // 自定义字段配置
    const sf = createForm.value.selectedFields
    const cf = createForm.value.customFields
    if (sf.length > 0 || cf.length > 0) {
      const fieldLabels = sf.map(k => {
        const found = DEFAULT_ARCHIVE_FIELDS.find(f => f.key === k)
        return found ? found.label : k
      })
      payload.custom_fields = [...fieldLabels, ...cf]
    }
    const res = await createBatch(payload)
    closeCreateModal()
    createForm.value = { name: '', policy_snapshot_id: '', notes: '', selectedFields: [], customFields: [] }
    showFieldPicker.value = false
    newCustomField.value = ''
    opMsg.value = { ok: true, text: '批次已创建' }
    await loadData()
    if (res.data?.batch_id) {
      router.push(`/batches/${res.data.batch_id}`)
    }
  } catch (e) {
    console.error('创建批次失败', e)
    opMsg.value = { ok: false, text: '创建批次失败：' + (e?.response?.data?.detail || e.message || '未知错误') }
  } finally {
    creating.value = false
  }
}

function formatDate(val) {
  return formatDateTime(val)
}

watch(
  () => route.query.create,
  (flag) => {
    showCreateModal.value = flag === '1' && canCreate.value
  },
  { immediate: true }
)

watch(hasActiveBatches, (active) => {
  if (active) {
    startAutoRefresh()
  } else {
    stopAutoRefresh()
  }
})

onMounted(async () => {
  await loadData()
  try {
    const res = await listPolicySnapshots()
    policySnapshots.value = res.data?.items ?? res.data ?? []
  } catch {}
  // 系统管理员加载租户列表用于筛选
  if (isSysAdmin.value) {
    try {
      const res = await listAllTenants()
      allTenants.value = res.data?.items ?? []
    } catch {}
  }
})

onBeforeUnmount(() => {
  stopAutoRefresh()
})
</script>

<style scoped>
/* Field chip */
.field-chip {
  display: inline-flex; align-items: center; gap: 4px;
  padding: 4px 10px; border-radius: 16px; font-size: 12px; font-weight: 500;
  border: 1px solid var(--gov-border); background: #fff; color: var(--gov-text-muted);
  cursor: pointer; transition: all .15s; user-select: none;
}
.field-chip:hover { border-color: #93c5fd; color: #3b82f6; }
.field-chip.active { background: #eff6ff; border-color: #93c5fd; color: #3b82f6; }

/* Transition */
.field-slide-enter-active { transition: all .25s ease-out; }
.field-slide-leave-active { transition: all .2s ease-in; }
.field-slide-enter-from, .field-slide-leave-to { opacity: 0; max-height: 0; transform: translateY(-8px); overflow: hidden; }
.field-slide-enter-to, .field-slide-leave-from { opacity: 1; max-height: 400px; transform: translateY(0); }
</style>
