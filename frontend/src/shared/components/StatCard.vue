<template>
  <div
    class="group relative overflow-hidden rounded-xl border border-[var(--gov-border)] bg-white px-5 py-4 transition-all duration-200 hover:shadow-lg hover:shadow-slate-200/50 hover:border-[var(--gov-border-strong)] hover:-translate-y-0.5"
  >
    <div class="flex items-start justify-between">
      <div class="min-w-0 flex-1">
        <p class="text-[11px] font-semibold uppercase tracking-wider text-[var(--gov-text-muted)] leading-tight">{{ label }}</p>
        <p class="mt-2.5 text-[28px] font-extrabold leading-none text-[var(--gov-text)] tracking-tight">
          <span v-if="loading" class="inline-block h-7 w-16 animate-pulse rounded-md bg-slate-100 align-middle"></span>
          <span v-else>{{ value }}</span>
        </p>
        <p v-if="sub && !loading" class="mt-2 text-[10px] leading-snug text-[var(--gov-text-muted)]">{{ sub }}</p>
      </div>
      <div class="flex h-11 w-11 flex-shrink-0 items-center justify-center rounded-xl shadow-sm" :class="iconBgClass">
        <svg class="h-5 w-5" :class="iconTextClass" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" :d="iconPath" />
        </svg>
      </div>
    </div>
    <div v-if="trend !== undefined && !loading" class="mt-2.5 flex items-center gap-1">
      <span
        class="inline-flex items-center gap-0.5 text-[10px] font-semibold"
        :class="trend >= 0 ? 'text-emerald-600' : 'text-red-500'"
      >
        <svg class="h-2.5 w-2.5" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" :d="trend >= 0 ? 'M4.5 19.5l15-15m0 0H8.25m11.25 0v11.25' : 'M4.5 4.5l15 15m0 0V8.25m0 11.25H8.25'" />
        </svg>
        {{ Math.abs(trend) }}%
      </span>
      <span class="text-[9px] text-[var(--gov-text-muted)]">vs 昨日</span>
    </div>
    <!-- Decorative accent line at bottom -->
    <div class="absolute bottom-0 left-0 right-0 h-[3px] opacity-0 transition-opacity duration-300 group-hover:opacity-100 rounded-b-xl" :class="accentBarClass"></div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  label: { type: String, required: true },
  value: { type: [String, Number], default: 0 },
  sub: { type: String, default: '' },
  color: { type: String, default: 'blue' },
  trend: { type: Number, default: undefined },
  loading: { type: Boolean, default: false },
  icon: { type: Object, default: null },
})

const colorMap = {
  blue:   { iconBg: 'bg-blue-50',    iconText: 'text-blue-500',    accent: 'bg-blue-500',    path: 'M3.75 3v11.25A2.25 2.25 0 006 16.5h2.25M3.75 3h-1.5m1.5 0h16.5m0 0h1.5m-1.5 0v11.25A2.25 2.25 0 0118 16.5h-2.25m-7.5 0h7.5m-7.5 0l-1 3m8.5-3l1 3m0 0l.5 1.5m-.5-1.5h-9.5m0 0l-.5 1.5' },
  green:  { iconBg: 'bg-emerald-50', iconText: 'text-emerald-500', accent: 'bg-emerald-500', path: 'M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z' },
  amber:  { iconBg: 'bg-amber-50',   iconText: 'text-amber-500',   accent: 'bg-amber-500',   path: 'M12 6v6h4.5m4.5 0a9 9 0 11-18 0 9 9 0 0118 0z' },
  purple: { iconBg: 'bg-purple-50',  iconText: 'text-purple-500',  accent: 'bg-purple-500',  path: 'M18 18.72a9.094 9.094 0 003.741-.479 3 3 0 00-4.682-2.72m.94 3.198l.001.031c0 .225-.012.447-.037.666A11.944 11.944 0 0112 21c-2.17 0-4.207-.576-5.963-1.584A6.062 6.062 0 016 18.719m12 0a5.971 5.971 0 00-.941-3.197m0 0A5.995 5.995 0 0012 12.75a5.995 5.995 0 00-5.058 2.772m0 0a3 3 0 00-4.681 2.72 8.986 8.986 0 003.74.477m.94-3.197a5.971 5.971 0 00-.94 3.197M15 6.75a3 3 0 11-6 0 3 3 0 016 0zm6 3a2.25 2.25 0 11-4.5 0 2.25 2.25 0 014.5 0zm-13.5 0a2.25 2.25 0 11-4.5 0 2.25 2.25 0 014.5 0z' },
  red:    { iconBg: 'bg-red-50',     iconText: 'text-red-500',     accent: 'bg-red-500',     path: 'M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126zM12 15.75h.007v.008H12v-.008z' },
  slate:  { iconBg: 'bg-slate-100',  iconText: 'text-slate-500',   accent: 'bg-slate-500',   path: 'M10.5 6h9.75M10.5 6a1.5 1.5 0 11-3 0m3 0a1.5 1.5 0 10-3 0M3.75 6H7.5m3 12h9.75m-9.75 0a1.5 1.5 0 01-3 0m3 0a1.5 1.5 0 00-3 0m-3.75 0H7.5m9-6h3.75m-3.75 0a1.5 1.5 0 01-3 0m3 0a1.5 1.5 0 00-3 0m-9.75 0h9.75' },
}

const c = computed(() => colorMap[props.color] || colorMap.blue)
const iconBgClass = computed(() => c.value.iconBg)
const iconTextClass = computed(() => c.value.iconText)
const accentBarClass = computed(() => c.value.accent)
const iconPath = computed(() => c.value.path)
</script>
