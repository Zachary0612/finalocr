<template>
  <AppShell>
    <div class="flex flex-1 flex-col gap-5 px-6 pt-6 pb-6 overflow-y-auto animate-slide-up">
      <!-- Page header -->
      <div class="flex items-center justify-between">
        <div>
          <h1 class="text-[22px] font-bold text-slate-900">系统管理仪表盘</h1>
          <p class="mt-1 text-[13px] text-slate-500">全平台运行状态实时监控，数据驱动运营决策。</p>
        </div>
        <div class="flex items-center gap-3">
          <span v-if="lastRefresh" class="text-[11px] text-slate-400">{{ lastRefreshText }}</span>
          <button
            @click="refresh"
            :disabled="loading"
            class="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 shadow-sm transition hover:bg-slate-50 hover:border-slate-300 disabled:opacity-50"
          >
            <svg :class="['h-3.5 w-3.5', loading && 'animate-spin']" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M16.023 9.348h4.992v-.001M2.985 19.644v-4.992m0 0h4.992m-4.993 0l3.181 3.183a8.25 8.25 0 0013.803-3.7M4.031 9.865a8.25 8.25 0 0113.803-3.7l3.181 3.182m0-4.991v4.99"/>
            </svg>
            刷新
          </button>
        </div>
      </div>

      <!-- Error -->
      <div v-if="error" class="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-2.5">
        <svg class="h-4 w-4 text-red-500 flex-shrink-0" fill="currentColor" viewBox="0 0 20 20"><path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.28 7.22a.75.75 0 00-1.06 1.06L8.94 10l-1.72 1.72a.75.75 0 101.06 1.06L10 11.06l1.72 1.72a.75.75 0 101.06-1.06L11.06 10l1.72-1.72a.75.75 0 00-1.06-1.06L10 8.94 8.28 7.22z" clip-rule="evenodd"/></svg>
        <span class="text-xs text-red-700">{{ error }}</span>
      </div>

      <!-- KPI Row 1: Primary metrics with gradients -->
      <div class="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <div v-for="card in primaryKpis" :key="card.label" class="group relative overflow-hidden rounded-xl border border-slate-200/60 bg-white p-4 shadow-sm transition-all hover:shadow-md hover:-translate-y-0.5">
          <div class="absolute inset-0 opacity-[0.03]" :class="card.gradient"></div>
          <div class="relative flex items-start justify-between">
            <div>
              <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-400">{{ card.label }}</p>
              <p class="mt-2 text-3xl font-extrabold tracking-tight" :class="card.textColor">
                <span v-if="loading" class="inline-block h-8 w-16 animate-pulse rounded bg-slate-100"></span>
                <span v-else>{{ card.value }}</span>
              </p>
              <p v-if="card.sub && !loading" class="mt-1 text-[11px] text-slate-400">{{ card.sub }}</p>
            </div>
            <div class="flex h-11 w-11 items-center justify-center rounded-xl" :class="card.iconBg">
              <svg class="h-5 w-5" :class="card.iconColor" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" :d="card.icon" />
              </svg>
            </div>
          </div>
          <div v-if="card.trend !== undefined && !loading" class="relative mt-3 flex items-center gap-1.5 border-t border-slate-100 pt-2">
            <span class="inline-flex items-center gap-0.5 text-[10px] font-bold" :class="card.trend >= 0 ? 'text-emerald-600' : 'text-red-500'">
              <svg class="h-3 w-3" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" :d="card.trend >= 0 ? 'M4.5 19.5l15-15m0 0H8.25m11.25 0v11.25' : 'M4.5 4.5l15 15m0 0V8.25m0 11.25H8.25'" />
              </svg>
              {{ card.trend >= 0 ? '+' : '' }}{{ card.trend }}%
            </span>
            <span class="text-[10px] text-slate-400">vs 昨日</span>
          </div>
        </div>
      </div>

      <!-- KPI Row 2: Secondary metrics -->
      <div class="grid grid-cols-3 gap-4 lg:grid-cols-6">
        <div v-for="card in secondaryKpis" :key="card.label" class="flex items-center gap-3 rounded-lg border border-slate-200/60 bg-white px-3.5 py-3 shadow-sm">
          <div class="flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-lg" :class="card.iconBg">
            <svg class="h-4 w-4" :class="card.iconColor" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" :d="card.icon" />
            </svg>
          </div>
          <div class="min-w-0">
            <p class="text-lg font-bold text-slate-800 leading-tight">
              <span v-if="loading" class="inline-block h-5 w-10 animate-pulse rounded bg-slate-100"></span>
              <span v-else>{{ card.value }}</span>
            </p>
            <p class="text-[10px] text-slate-400 truncate">{{ card.label }}</p>
          </div>
        </div>
      </div>

      <!-- Charts Row -->
      <div class="grid gap-5 lg:grid-cols-3">
        <!-- Trend Chart (span 2) -->
        <div class="lg:col-span-2 rounded-xl border border-slate-200/60 bg-white p-5 shadow-sm">
          <div class="flex items-center justify-between mb-4">
            <h3 class="text-sm font-bold text-slate-800">近 7 天数据趋势</h3>
            <div class="flex gap-4">
              <span class="flex items-center gap-1.5 text-[10px] text-slate-500">
                <span class="h-2 w-2 rounded-full bg-blue-500"></span> 批次
              </span>
              <span class="flex items-center gap-1.5 text-[10px] text-slate-500">
                <span class="h-2 w-2 rounded-full bg-emerald-500"></span> 归档
              </span>
              <span class="flex items-center gap-1.5 text-[10px] text-slate-500">
                <span class="h-2 w-2 rounded-full bg-amber-500"></span> 页面
              </span>
            </div>
          </div>
          <div class="h-[260px]">
            <Line v-if="!loading && trendData" :data="trendData" :options="trendOptions" />
            <div v-else class="flex h-full items-center justify-center"><div class="h-32 w-full animate-pulse rounded-lg bg-slate-50"></div></div>
          </div>
        </div>

        <!-- Batch Status Pie -->
        <div class="rounded-xl border border-slate-200/60 bg-white p-5 shadow-sm">
          <h3 class="text-sm font-bold text-slate-800 mb-4">批次状态分布</h3>
          <div class="h-[260px] flex items-center justify-center">
            <Doughnut v-if="!loading && batchPieData" :data="batchPieData" :options="pieOptions" />
            <div v-else class="h-48 w-48 animate-pulse rounded-full bg-slate-50"></div>
          </div>
        </div>
      </div>

      <!-- Bottom Row -->
      <div class="grid gap-5 lg:grid-cols-3">
        <!-- Review Task Bar -->
        <div class="rounded-xl border border-slate-200/60 bg-white p-5 shadow-sm">
          <h3 class="text-sm font-bold text-slate-800 mb-4">审核任务类型</h3>
          <div class="h-[220px]">
            <Bar v-if="!loading && reviewBarData" :data="reviewBarData" :options="barOptions" />
            <div v-else class="flex h-full items-center justify-center"><div class="h-full w-full animate-pulse rounded-lg bg-slate-50"></div></div>
          </div>
        </div>

        <!-- Tenant Ranking -->
        <div class="rounded-xl border border-slate-200/60 bg-white p-5 shadow-sm">
          <h3 class="text-sm font-bold text-slate-800 mb-4">租户批次排行</h3>
          <div v-if="loading" class="space-y-3">
            <div v-for="i in 5" :key="i" class="flex items-center gap-3">
              <div class="h-4 w-4 animate-pulse rounded bg-slate-100"></div>
              <div class="h-3 flex-1 animate-pulse rounded bg-slate-100"></div>
              <div class="h-3 w-8 animate-pulse rounded bg-slate-100"></div>
            </div>
          </div>
          <div v-else class="space-y-2.5">
            <div v-for="(tenant, idx) in tenantRanking" :key="tenant.tenant_id" class="group flex items-center gap-3">
              <span class="flex h-5 w-5 flex-shrink-0 items-center justify-center rounded-md text-[10px] font-bold"
                :class="idx === 0 ? 'bg-amber-100 text-amber-700' : idx === 1 ? 'bg-slate-100 text-slate-600' : idx === 2 ? 'bg-orange-50 text-orange-600' : 'bg-slate-50 text-slate-400'">
                {{ idx + 1 }}
              </span>
              <div class="min-w-0 flex-1">
                <div class="flex items-center justify-between">
                  <span class="truncate text-xs font-medium text-slate-700">{{ tenant.name }}</span>
                  <span class="text-[11px] font-bold text-slate-500 ml-2">{{ tenant.count }}</span>
                </div>
                <div class="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                  <div class="h-full rounded-full transition-all duration-700"
                    :class="idx === 0 ? 'bg-blue-500' : idx === 1 ? 'bg-blue-400' : 'bg-blue-300'"
                    :style="{ width: `${maxTenantCount ? (tenant.count / maxTenantCount) * 100 : 0}%` }"></div>
                </div>
              </div>
            </div>
            <div v-if="!tenantRanking.length" class="py-8 text-center text-xs text-slate-400">暂无数据</div>
          </div>
        </div>

        <!-- System Health -->
        <div class="rounded-xl border border-slate-200/60 bg-white p-5 shadow-sm">
          <h3 class="text-sm font-bold text-slate-800 mb-4">系统运行状况</h3>
          <div v-if="loading" class="space-y-4">
            <div v-for="i in 4" :key="i" class="h-10 animate-pulse rounded-lg bg-slate-50"></div>
          </div>
          <div v-else class="space-y-3">
            <!-- OCR Engine -->
            <div class="rounded-lg border border-slate-100 p-3">
              <div class="flex items-center justify-between mb-1.5">
                <span class="text-[11px] font-semibold text-slate-600">OCR 引擎</span>
                <span class="flex items-center gap-1 text-[10px] font-bold" :class="s.ocrFailed > 0 ? 'text-amber-600' : 'text-emerald-600'">
                  <span class="h-1.5 w-1.5 rounded-full" :class="s.ocrFailed > 0 ? 'bg-amber-500' : 'bg-emerald-500'"></span>
                  {{ s.ocrFailed > 0 ? '有异常' : '正常' }}
                </span>
              </div>
              <div class="grid grid-cols-3 gap-2 text-center">
                <div>
                  <p class="text-sm font-bold text-emerald-600">{{ s.ocrCompleted }}</p>
                  <p class="text-[9px] text-slate-400">完成</p>
                </div>
                <div>
                  <p class="text-sm font-bold text-blue-600">{{ s.ocrProcessing }}</p>
                  <p class="text-[9px] text-slate-400">处理中</p>
                </div>
                <div>
                  <p class="text-sm font-bold text-red-500">{{ s.ocrFailed }}</p>
                  <p class="text-[9px] text-slate-400">失败</p>
                </div>
              </div>
            </div>
            <!-- Rework -->
            <div class="rounded-lg border border-slate-100 p-3">
              <div class="flex items-center justify-between mb-1.5">
                <span class="text-[11px] font-semibold text-slate-600">返工追踪</span>
                <span class="text-[10px] font-bold" :class="s.reworkPending > 0 ? 'text-amber-600' : 'text-emerald-600'">
                  {{ s.reworkPending }} 待处理
                </span>
              </div>
              <div class="grid grid-cols-3 gap-2 text-center">
                <div>
                  <p class="text-sm font-bold text-amber-600">{{ s.reworkPending }}</p>
                  <p class="text-[9px] text-slate-400">待处理</p>
                </div>
                <div>
                  <p class="text-sm font-bold text-blue-600">{{ s.reworkInProgress }}</p>
                  <p class="text-[9px] text-slate-400">进行中</p>
                </div>
                <div>
                  <p class="text-sm font-bold text-emerald-600">{{ s.reworkDone }}</p>
                  <p class="text-[9px] text-slate-400">已完成</p>
                </div>
              </div>
            </div>
            <!-- Fail Rate -->
            <div class="rounded-lg border p-3" :class="s.failRate24h > 10 ? 'border-red-200 bg-red-50/50' : 'border-slate-100'">
              <div class="flex items-center justify-between">
                <span class="text-[11px] font-semibold text-slate-600">24h 失败率</span>
                <span class="text-lg font-extrabold" :class="s.failRate24h > 10 ? 'text-red-600' : s.failRate24h > 0 ? 'text-amber-600' : 'text-emerald-600'">
                  {{ s.failRate24h }}%
                </span>
              </div>
              <div class="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                <div class="h-full rounded-full transition-all duration-500"
                  :class="s.failRate24h > 10 ? 'bg-red-500' : s.failRate24h > 0 ? 'bg-amber-500' : 'bg-emerald-500'"
                  :style="{ width: `${Math.min(s.failRate24h, 100)}%` }"></div>
              </div>
              <p class="mt-1 text-[10px] text-slate-400">{{ s.failed24h }}/{{ s.total24h }} 批次</p>
            </div>
            <!-- Pending Review -->
            <div class="rounded-lg border border-slate-100 p-3">
              <div class="flex items-center justify-between">
                <span class="text-[11px] font-semibold text-slate-600">待审核任务</span>
                <span class="text-lg font-extrabold text-purple-600">{{ s.pendingReview }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </AppShell>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  ArcElement,
  Title,
  Tooltip,
  Legend,
  Filler,
} from 'chart.js'
import { Line, Doughnut, Bar } from 'vue-chartjs'

import AppShell from '@/layouts/AppShell.vue'
import { getAdminDashboardStats } from '@/api/archive.js'

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, BarElement, ArcElement, Title, Tooltip, Legend, Filler)

const loading = ref(true)
const error = ref('')
const lastRefresh = ref(null)
const s = ref({})

const lastRefreshText = computed(() => {
  if (!lastRefresh.value) return ''
  return lastRefresh.value.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' }) + ' 更新'
})

const tenantRanking = computed(() => s.value.tenantRanking || [])
const maxTenantCount = computed(() => Math.max(...tenantRanking.value.map(t => t.count), 1))

const primaryKpis = computed(() => {
  const d = s.value
  const batchTrend = d.yesterdayBatches ? Math.round(((d.todayBatches - d.yesterdayBatches) / d.yesterdayBatches) * 100) : undefined
  return [
    {
      label: '总批次',
      value: d.totalBatches ?? '—',
      sub: `今日 +${d.todayBatches ?? 0}`,
      trend: batchTrend,
      icon: 'M6.429 9.75L2.25 12l4.179 2.25m0-4.5l5.571 3 5.571-3m-11.142 0L2.25 7.5 12 2.25l9.75 5.25-4.179 2.25m0 0L21.75 12l-4.179 2.25m0 0l4.179 2.25L12 21.75 2.25 16.5l4.179-2.25m11.142 0l-5.571 3-5.571-3',
      iconBg: 'bg-blue-50', iconColor: 'text-blue-600', textColor: 'text-blue-700', gradient: 'bg-gradient-to-br from-blue-500 to-blue-600',
    },
    {
      label: '已归档',
      value: d.totalArchives ?? '—',
      sub: `${d.totalPages ?? 0} 总页面`,
      icon: 'M20.25 7.5l-.625 10.632a2.25 2.25 0 01-2.247 2.118H6.622a2.25 2.25 0 01-2.247-2.118L3.75 7.5M10 11.25h4M3.375 7.5h17.25c.621 0 1.125-.504 1.125-1.125v-1.5c0-.621-.504-1.125-1.125-1.125H3.375c-.621 0-1.125.504-1.125 1.125v1.5c0 .621.504 1.125 1.125 1.125z',
      iconBg: 'bg-emerald-50', iconColor: 'text-emerald-600', textColor: 'text-emerald-700', gradient: 'bg-gradient-to-br from-emerald-500 to-emerald-600',
    },
    {
      label: '租户数',
      value: d.tenants ?? '—',
      sub: `${d.activeUsers ?? 0} 活跃用户`,
      icon: 'M18 18.72a9.094 9.094 0 003.741-.479 3 3 0 00-4.682-2.72m.94 3.198l.001.031c0 .225-.012.447-.037.666A11.944 11.944 0 0112 21c-2.17 0-4.207-.576-5.963-1.584A6.062 6.062 0 016 18.719m12 0a5.971 5.971 0 00-.941-3.197m0 0A5.995 5.995 0 0012 12.75a5.995 5.995 0 00-5.058 2.772m0 0a3 3 0 00-4.681 2.72 8.986 8.986 0 003.74.477m.94-3.197a5.971 5.971 0 00-.94 3.197M15 6.75a3 3 0 11-6 0 3 3 0 016 0zm6 3a2.25 2.25 0 11-4.5 0 2.25 2.25 0 014.5 0zm-13.5 0a2.25 2.25 0 11-4.5 0 2.25 2.25 0 014.5 0z',
      iconBg: 'bg-purple-50', iconColor: 'text-purple-600', textColor: 'text-purple-700', gradient: 'bg-gradient-to-br from-purple-500 to-purple-600',
    },
    {
      label: '处理中',
      value: d.processingBatches ?? '—',
      sub: `${d.pendingReview ?? 0} 待审核`,
      icon: 'M12 6v6h4.5m4.5 0a9 9 0 11-18 0 9 9 0 0118 0z',
      iconBg: 'bg-amber-50', iconColor: 'text-amber-600', textColor: 'text-amber-700', gradient: 'bg-gradient-to-br from-amber-500 to-amber-600',
    },
  ]
})

const secondaryKpis = computed(() => {
  const d = s.value
  return [
    { label: '总用户', value: d.users ?? '—', icon: 'M15.75 6a3.75 3.75 0 11-7.5 0 3.75 3.75 0 017.5 0zM4.501 20.118a7.5 7.5 0 0114.998 0A17.933 17.933 0 0112 21.75c-2.676 0-5.216-.584-7.499-1.632z', iconBg: 'bg-indigo-50', iconColor: 'text-indigo-500' },
    { label: 'OCR任务', value: d.totalOcrTasks ?? '—', icon: 'M3.75 4.875c0-.621.504-1.125 1.125-1.125h4.5c.621 0 1.125.504 1.125 1.125v4.5c0 .621-.504 1.125-1.125 1.125h-4.5A1.125 1.125 0 013.75 9.375v-4.5zM3.75 14.625c0-.621.504-1.125 1.125-1.125h4.5c.621 0 1.125.504 1.125 1.125v4.5c0 .621-.504 1.125-1.125 1.125h-4.5a1.125 1.125 0 01-1.125-1.125v-4.5zM13.5 4.875c0-.621.504-1.125 1.125-1.125h4.5c.621 0 1.125.504 1.125 1.125v4.5c0 .621-.504 1.125-1.125 1.125h-4.5A1.125 1.125 0 0113.5 9.375v-4.5z', iconBg: 'bg-sky-50', iconColor: 'text-sky-500' },
    { label: '审核任务', value: d.totalReviewTasks ?? '—', icon: 'M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z', iconBg: 'bg-teal-50', iconColor: 'text-teal-500' },
    { label: '返工任务', value: d.totalReworkTasks ?? '—', icon: 'M16.023 9.348h4.992v-.001M2.985 19.644v-4.992m0 0h4.992m-4.993 0l3.181 3.183a8.25 8.25 0 0013.803-3.7M4.031 9.865a8.25 8.25 0 0113.803-3.7l3.181 3.182m0-4.991v4.99', iconBg: 'bg-orange-50', iconColor: 'text-orange-500' },
    { label: '总页面', value: d.totalPages ?? '—', icon: 'M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m2.25 0H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z', iconBg: 'bg-rose-50', iconColor: 'text-rose-500' },
    { label: '24h失败率', value: `${s.value.failRate24h ?? 0}%`, icon: 'M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126zM12 15.75h.007v.008H12v-.008z', iconBg: s.value.failRate24h > 0 ? 'bg-red-50' : 'bg-emerald-50', iconColor: s.value.failRate24h > 0 ? 'text-red-500' : 'text-emerald-500' },
  ]
})

// Chart data
const trendData = computed(() => {
  const d = s.value
  if (!d.trendLabels) return null
  return {
    labels: d.trendLabels,
    datasets: [
      {
        label: '批次',
        data: d.trendBatches,
        borderColor: '#3b82f6',
        backgroundColor: 'rgba(59,130,246,0.08)',
        fill: true,
        tension: 0.4,
        pointRadius: 4,
        pointHoverRadius: 6,
        pointBackgroundColor: '#3b82f6',
        borderWidth: 2.5,
      },
      {
        label: '归档',
        data: d.trendArchives,
        borderColor: '#10b981',
        backgroundColor: 'rgba(16,185,129,0.06)',
        fill: true,
        tension: 0.4,
        pointRadius: 4,
        pointHoverRadius: 6,
        pointBackgroundColor: '#10b981',
        borderWidth: 2.5,
      },
      {
        label: '页面',
        data: d.trendPages,
        borderColor: '#f59e0b',
        backgroundColor: 'rgba(245,158,11,0.04)',
        fill: true,
        tension: 0.4,
        pointRadius: 3,
        pointHoverRadius: 5,
        pointBackgroundColor: '#f59e0b',
        borderWidth: 2,
        borderDash: [4, 4],
      },
    ],
  }
})

const trendOptions = {
  responsive: true,
  maintainAspectRatio: false,
  interaction: { mode: 'index', intersect: false },
  plugins: {
    legend: { display: false },
    tooltip: {
      backgroundColor: 'rgba(15,23,42,0.9)',
      titleFont: { size: 11 },
      bodyFont: { size: 11 },
      padding: 10,
      cornerRadius: 8,
    },
  },
  scales: {
    x: {
      grid: { display: false },
      ticks: { font: { size: 10 }, color: '#94a3b8' },
    },
    y: {
      beginAtZero: true,
      grid: { color: 'rgba(148,163,184,0.08)' },
      ticks: { font: { size: 10 }, color: '#94a3b8', stepSize: 1 },
    },
  },
}

const PIE_COLORS = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899', '#06b6d4', '#84cc16']

const batchPieData = computed(() => {
  const dist = s.value.batchStatusDist
  if (!dist?.length) return null
  return {
    labels: dist.map(d => d.label),
    datasets: [{
      data: dist.map(d => d.value),
      backgroundColor: PIE_COLORS.slice(0, dist.length),
      borderWidth: 2,
      borderColor: '#fff',
      hoverOffset: 6,
    }],
  }
})

const pieOptions = {
  responsive: true,
  maintainAspectRatio: false,
  cutout: '55%',
  plugins: {
    legend: {
      position: 'bottom',
      labels: { font: { size: 10 }, padding: 12, usePointStyle: true, pointStyleWidth: 8 },
    },
    tooltip: {
      backgroundColor: 'rgba(15,23,42,0.9)',
      titleFont: { size: 11 },
      bodyFont: { size: 11 },
      padding: 10,
      cornerRadius: 8,
    },
  },
}

const BAR_COLORS = ['#6366f1', '#3b82f6', '#14b8a6', '#f59e0b', '#ef4444', '#ec4899']

const reviewBarData = computed(() => {
  const dist = s.value.reviewTypeDist
  if (!dist?.length) return null
  return {
    labels: dist.map(d => d.label),
    datasets: [{
      data: dist.map(d => d.value),
      backgroundColor: BAR_COLORS.slice(0, dist.length),
      borderRadius: 6,
      maxBarThickness: 36,
    }],
  }
})

const barOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: { display: false },
    tooltip: {
      backgroundColor: 'rgba(15,23,42,0.9)',
      titleFont: { size: 11 },
      bodyFont: { size: 11 },
      padding: 10,
      cornerRadius: 8,
    },
  },
  scales: {
    x: {
      grid: { display: false },
      ticks: { font: { size: 10 }, color: '#94a3b8' },
    },
    y: {
      beginAtZero: true,
      grid: { color: 'rgba(148,163,184,0.08)' },
      ticks: { font: { size: 10 }, color: '#94a3b8', stepSize: 1 },
    },
  },
}

async function refresh() {
  loading.value = true
  error.value = ''
  try {
    const { data } = await getAdminDashboardStats()
    s.value = data || {}
    lastRefresh.value = new Date()
  } catch (err) {
    error.value = err?.response?.data?.detail || '仪表盘数据加载失败'
  } finally {
    loading.value = false
  }
}

onMounted(refresh)
</script>
