<template>
  <div class="overflow-hidden rounded-lg border border-[var(--gov-border)] bg-white shadow-sm">
    <!-- Filter bar slot -->
    <div v-if="$slots.filters" class="border-b border-[var(--gov-border)] bg-[var(--gov-surface-muted)]/50 px-4 py-2.5">
      <slot name="filters" />
    </div>

    <!-- Table -->
    <div class="overflow-x-auto overflow-y-auto" style="max-height: calc(100vh - 260px);">
      <table class="w-full text-sm">
        <thead class="sticky top-0 z-10 bg-slate-50">
          <tr class="border-b border-[var(--gov-border)] bg-slate-50">
            <th v-if="selectable" class="w-10 px-3 py-2.5">
              <input type="checkbox" :checked="allSelected" :indeterminate="someSelected" @change="toggleAll" class="h-3.5 w-3.5 rounded border-slate-300 text-[var(--gov-primary)] focus:ring-[var(--gov-primary)] cursor-pointer" />
            </th>
            <th
              v-for="col in columns"
              :key="col.key"
              class="px-4 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wide text-[var(--gov-text-muted)]"
              :style="col.width ? { width: col.width } : {}"
            >
              {{ col.label }}
            </th>
            <th v-if="$slots.actions" class="px-4 py-2.5 text-right text-[11px] font-semibold uppercase tracking-wide text-[var(--gov-text-muted)]">
              操作
            </th>
          </tr>
        </thead>
        <tbody class="divide-y divide-[var(--gov-border)]">
          <tr v-if="loading">
            <td :colspan="columns.length + ($slots.actions ? 1 : 0) + (selectable ? 1 : 0)" class="py-16 text-center">
              <div class="flex items-center justify-center gap-2 text-[var(--gov-text-muted)]">
                <svg class="h-5 w-5 animate-spin" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                  <path d="M4 12a8 8 0 018-8v4l3-3-3-3v4a8 8 0 100 16 8 8 0 008-8h-4" />
                </svg>
                加载中…
              </div>
            </td>
          </tr>
          <tr v-else-if="!rows.length">
            <td :colspan="columns.length + ($slots.actions ? 1 : 0) + (selectable ? 1 : 0)" class="py-16 text-center text-sm text-[var(--gov-text-muted)]">
              {{ emptyText }}
            </td>
          </tr>
          <tr
            v-else
            v-for="(row, idx) in rows"
            :key="rowKey ? row[rowKey] : idx"
            class="transition-colors hover:bg-blue-50/30"
            :class="clickable ? 'cursor-pointer' : ''"
            @click="clickable ? $emit('row-click', row) : undefined"
          >
            <td v-if="selectable" class="px-3 py-3" @click.stop>
              <input type="checkbox" :checked="isSelected(row)" :disabled="rowSelectable && !rowSelectable(row)" @change="toggleRow(row)" class="h-3.5 w-3.5 rounded border-slate-300 text-[var(--gov-primary)] focus:ring-[var(--gov-primary)]" :class="rowSelectable && !rowSelectable(row) ? 'opacity-30 cursor-not-allowed' : 'cursor-pointer'" />
            </td>
            <td
              v-for="col in columns"
              :key="col.key"
              class="px-4 py-3 text-[var(--gov-text)]"
              :class="col.mono ? 'font-mono text-xs' : ''"
            >
              <slot :name="`cell-${col.key}`" :row="row" :value="getVal(row, col.key)">
                <span :class="col.muted ? 'text-[var(--gov-text-muted)]' : ''">{{ getVal(row, col.key) ?? '—' }}</span>
              </slot>
            </td>
            <td v-if="$slots.actions" class="px-4 py-3 text-right">
              <slot name="actions" :row="row" />
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Pagination -->
    <div v-if="total > pageSize" class="flex items-center justify-between border-t border-[var(--gov-border)] bg-slate-50/40 px-5 py-3">
      <p class="text-xs text-[var(--gov-text-muted)]">
        共 <span class="font-semibold text-[var(--gov-text)]">{{ total }}</span> 条，第 {{ page }} / {{ totalPages }} 页
      </p>
      <div class="flex items-center gap-1">
        <button
          :disabled="page <= 1"
          class="flex h-7 w-7 items-center justify-center rounded-lg text-sm font-medium transition-all bg-white border border-[var(--gov-border)] text-[var(--gov-text-muted)] hover:bg-slate-50 hover:border-[var(--gov-border-strong)] disabled:opacity-40 disabled:cursor-not-allowed"
          @click="$emit('page-change', page - 1)"
        >‹</button>
        <template v-for="p in pageNums" :key="p">
          <span v-if="p === '…'" class="px-1 text-slate-400">…</span>
          <button
            v-else
            class="flex h-7 w-7 items-center justify-center rounded-lg text-sm font-medium transition-all"
            :class="p === page ? 'bg-[var(--gov-primary)] text-white' : 'bg-white border border-[var(--gov-border)] text-[var(--gov-text-muted)] hover:bg-slate-50 hover:border-[var(--gov-border-strong)]'"
            @click="$emit('page-change', p)"
          >{{ p }}</button>
        </template>
        <button
          :disabled="page >= totalPages"
          class="flex h-7 w-7 items-center justify-center rounded-lg text-sm font-medium transition-all bg-white border border-[var(--gov-border)] text-[var(--gov-text-muted)] hover:bg-slate-50 hover:border-[var(--gov-border-strong)] disabled:opacity-40 disabled:cursor-not-allowed"
          @click="$emit('page-change', page + 1)"
        >›</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  columns: { type: Array, required: true }, // [{ key, label, width?, mono?, muted? }]
  rows: { type: Array, default: () => [] },
  rowKey: { type: String, default: 'id' },
  loading: { type: Boolean, default: false },
  emptyText: { type: String, default: '暂无数据' },
  total: { type: Number, default: 0 },
  page: { type: Number, default: 1 },
  pageSize: { type: Number, default: 20 },
  clickable: { type: Boolean, default: false },
  selectable: { type: Boolean, default: false },
  rowSelectable: { type: Function, default: null },
  selectedKeys: { type: Set, default: () => new Set() },
})

const emit = defineEmits(['row-click', 'page-change', 'selection-change'])

const selectableRows = computed(() => props.rowSelectable ? props.rows.filter(r => props.rowSelectable(r)) : props.rows)
const allSelected = computed(() => selectableRows.value.length > 0 && selectableRows.value.every(r => props.selectedKeys.has(r[props.rowKey])))
const someSelected = computed(() => !allSelected.value && selectableRows.value.some(r => props.selectedKeys.has(r[props.rowKey])))

function isSelected(row) {
  return props.selectedKeys.has(row[props.rowKey])
}

function toggleRow(row) {
  const next = new Set(props.selectedKeys)
  const key = row[props.rowKey]
  if (next.has(key)) { next.delete(key) } else { next.add(key) }
  emit('selection-change', next)
}

function toggleAll() {
  const next = new Set(props.selectedKeys)
  const targets = selectableRows.value
  if (allSelected.value) {
    targets.forEach(r => next.delete(r[props.rowKey]))
  } else {
    targets.forEach(r => next.add(r[props.rowKey]))
  }
  emit('selection-change', next)
}

function getVal(row, key) {
  return key.split('.').reduce((obj, k) => obj?.[k], row)
}

const totalPages = computed(() => Math.max(1, Math.ceil(props.total / props.pageSize)))

const pageNums = computed(() => {
  const total = totalPages.value
  const current = props.page
  if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1)
  const pages = []
  if (current <= 4) {
    for (let i = 1; i <= 5; i++) pages.push(i)
    pages.push('…')
    pages.push(total)
  } else if (current >= total - 3) {
    pages.push(1)
    pages.push('…')
    for (let i = total - 4; i <= total; i++) pages.push(i)
  } else {
    pages.push(1)
    pages.push('…')
    for (let i = current - 1; i <= current + 1; i++) pages.push(i)
    pages.push('…')
    pages.push(total)
  }
  return pages
})
</script>
