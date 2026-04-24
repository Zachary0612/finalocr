<template>
  <AppShell>
    <template #review-toolbar>
      <div class="flex items-center gap-3">
        <button @click="$router.back()" class="inline-flex items-center gap-1 text-[11px] text-[var(--gov-text-muted)] hover:text-[var(--gov-primary)] transition-colors">
          <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M15.75 19.5L8.25 12l7.5-7.5"/></svg>
          返回
        </button>
        <span class="h-4 w-px bg-slate-200"></span>
        <span class="font-mono text-xs text-[var(--gov-text-muted)]">#{{ taskId }}</span>
        <StatusBadge :status="task?.status" />
        <span class="text-[11px] font-semibold text-[var(--gov-primary)]">结构审核</span>
        <!-- Progress -->
        <div class="hidden sm:flex items-center gap-2 ml-2">
          <div class="w-24 h-1.5 rounded-full bg-slate-200 overflow-hidden">
            <div class="h-full rounded-full bg-[var(--gov-primary)] transition-all duration-300" :style="{ width: progressPercent + '%' }"></div>
          </div>
          <span class="text-[11px] tabular-nums text-[var(--gov-text-muted)]">{{ confirmedCount }}/{{ docs.length }}</span>
        </div>
        <div class="ml-auto flex items-center gap-2">
          <span v-if="refreshStatusText" class="hidden lg:inline">{{ refreshStatusText }}</span>
          <button @click="handleManualRefresh" :disabled="refreshing" class="h-8 rounded-md border border-[var(--gov-border)] px-3 text-[11px] text-[var(--gov-text-muted)] hover:bg-slate-50 disabled:opacity-50">
            {{ refreshing ? '刷新中...' : '刷新' }}
          </button>
        </div>
        <div v-if="!isTaskReadOnly" class="hidden md:inline-flex items-center gap-1.5 text-[11px] text-[var(--gov-text-muted)]">
          <span class="gov-kbd">&uarr;</span><span class="gov-kbd">&darr;</span> 切换件
          <span class="gov-kbd ml-1">Space</span> 确认
          <span class="gov-kbd ml-1">Enter</span> 提交
        </div>
      </div>
    </template>

    <div class="box-border h-[calc(100vh-3rem)] min-w-0 overflow-hidden bg-[#f4f7fb] p-2">
      <!-- Loading / error -->
      <div v-if="loadError" class="w-full flex items-center justify-center p-8">
        <div class="max-w-sm rounded-lg border border-red-200 bg-red-50 px-5 py-4 text-center">
          <p class="text-sm text-red-700">{{ loadError }}</p>
          <button class="mt-3 text-xs font-medium text-red-600 hover:underline" @click="$router.back()">返回</button>
        </div>
      </div>

      <!-- Left: doc list -->
      <div v-if="!loadError" class="h-full min-h-0 overflow-hidden">
      <div class="flex h-full min-h-0 items-stretch gap-2">
      <aside class="w-[172px] xl:w-[196px] rounded-lg border border-slate-200 bg-white flex flex-col flex-shrink-0 overflow-hidden min-h-0 shadow-sm">
        <div class="px-3 py-2.5 border-b border-[var(--gov-border)] bg-gradient-to-b from-slate-50 to-white">
          <div class="flex items-center justify-between">
            <span class="text-[13px] font-semibold text-[var(--gov-text)]">材料分件</span>
            <span class="rounded-full bg-[var(--gov-primary-soft)] px-2 py-0.5 text-[10px] font-semibold text-[var(--gov-primary)]">{{ docs.length }} 件</span>
          </div>
          <div class="mt-1.5 flex items-center gap-2">
            <span v-if="needAttentionCount > 0" class="text-[10px] font-semibold text-amber-600 bg-amber-50 rounded px-1.5 py-0.5">
              {{ needAttentionCount }} 需关注
            </span>
            <span v-else-if="docs.length > 0" class="text-[10px] font-semibold text-green-600 bg-green-50 rounded px-1.5 py-0.5">
              全部正常
            </span>
          </div>
        </div>

        <!-- Batch confirm -->
        <div v-if="hasUnconfirmedSafe && !isTaskReadOnly" class="px-3 py-2 border-b border-[var(--gov-border)] bg-[var(--gov-surface-muted)]">
          <button @click="confirmAllSafe"
            class="w-full h-7 text-[11px] font-medium rounded-md border border-green-300 text-green-700 bg-green-50 hover:bg-green-100 transition-colors flex items-center justify-center gap-1.5">
            <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
            确认所有低风险件
          </button>
        </div>

        <!-- Draggable doc list -->
        <div class="flex-1 overflow-y-auto" ref="docListRef">
          <div
            v-for="(doc, idx) in docs"
            :key="doc.id || doc.doc_id || idx"
            class="group w-full flex items-center gap-2 px-3 py-2 text-left transition-all cursor-pointer select-none border-l-[3px]"
            :class="[
              selectedIdx === idx
                ? 'bg-blue-50/80 border-l-[var(--gov-primary)]'
                : doc._confirmed
                  ? 'border-l-green-400 bg-green-50/20 hover:bg-green-50/50'
                  : 'border-l-transparent hover:bg-slate-50/80',
              dragOverIdx === idx ? 'ring-2 ring-[var(--gov-primary)]/30 ring-inset' : ''
            ]"
            :draggable="!isTaskReadOnly"
            @dragstart="!isTaskReadOnly && onDragStart(idx, $event)"
            @dragover.prevent="!isTaskReadOnly && (dragOverIdx = idx)"
            @dragleave="dragOverIdx = -1"
            @drop="!isTaskReadOnly && onDrop(idx)"
            @click="selectDoc(idx)"
          >
            <!-- Confirmed check or sequence -->
            <span v-if="doc._confirmed" class="flex-shrink-0 w-5 h-5 rounded-full bg-green-500 flex items-center justify-center shadow-sm">
              <svg class="h-3 w-3 text-white" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5"/></svg>
            </span>
            <span v-else class="flex-shrink-0 w-5 h-5 rounded flex items-center justify-center text-[10px] font-bold" :class="docSeqClass(doc)">
              {{ idx + 1 }}
            </span>

            <div class="min-w-0 flex-1">
              <p class="text-[11px] font-medium text-[var(--gov-text)] truncate leading-tight">{{ doc.title || doc.name || `件 ${idx + 1}` }}</p>
              <div class="flex items-center gap-1.5 mt-0.5">
                <span class="text-[10px] text-[var(--gov-text-muted)] tabular-nums">第{{ doc.start_page ?? '?' }}–{{ doc.end_page ?? '?' }}页</span>
                <span v-if="docConfidence(doc) != null" class="text-[10px] font-bold tabular-nums" :class="confColor(docConfidence(doc))">
                  {{ (docConfidence(doc) * 100).toFixed(0) }}%
                </span>
              </div>
            </div>

            <!-- Drag handle + risk tag stacked vertically to save space -->
            <div class="flex flex-col items-center gap-0.5 flex-shrink-0">
              <span v-if="!isTaskReadOnly" class="text-slate-300 group-hover:text-slate-400 cursor-grab opacity-0 group-hover:opacity-100 transition-opacity">
                <svg class="h-3 w-3" fill="currentColor" viewBox="0 0 16 16"><circle cx="5" cy="3" r="1.2"/><circle cx="11" cy="3" r="1.2"/><circle cx="5" cy="8" r="1.2"/><circle cx="11" cy="8" r="1.2"/><circle cx="5" cy="13" r="1.2"/><circle cx="11" cy="13" r="1.2"/></svg>
              </span>
              <span v-if="doc.risk_level && doc.risk_level !== 'none'" class="rounded px-1 py-0.5 text-[8px] font-semibold leading-none"
                :class="riskTagClass(doc.risk_level)">
                {{ doc.risk_level === 'high' ? '高' : '中' }}
              </span>
            </div>
          </div>
        </div>

        <!-- Structure operations — boundary correction toolbar -->
        <div class="border-t border-[var(--gov-border)] flex-shrink-0 bg-slate-50/80">
          <!-- Primary actions row -->
          <div class="px-3 py-2.5 flex items-center gap-2">
            <button @click="mergeWithPrev" :disabled="selectedIdx <= 0"
              class="flex-1 inline-flex items-center justify-center gap-1.5 h-8 text-[11px] font-semibold rounded-lg border border-blue-200 text-blue-700 bg-blue-50 hover:bg-blue-100 hover:border-blue-300 disabled:opacity-30 disabled:hover:bg-blue-50 transition-all"
              title="将当前件合并到前一件（Shift+M）">
              <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M7.5 21L3 16.5m0 0L7.5 12M3 16.5h13.5m0-13.5L21 7.5m0 0L16.5 12M21 7.5H7.5"/></svg>
              合并到前件
            </button>
            <button @click="splitAsNew" :disabled="selectedIdx < 0"
              class="flex-1 inline-flex items-center justify-center gap-1.5 h-8 text-[11px] font-semibold rounded-lg border border-emerald-200 text-emerald-700 bg-emerald-50 hover:bg-emerald-100 hover:border-emerald-300 disabled:opacity-30 disabled:hover:bg-emerald-50 transition-all"
              title="从当前页拆分为新件（Shift+S）">
              <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M7.5 3.75H4.875c-.621 0-1.125.504-1.125 1.125v16.5c0 .621.504 1.125 1.125 1.125h14.25c.621 0 1.125-.504 1.125-1.125V4.875c0-.621-.504-1.125-1.125-1.125H16.5M7.5 3.75V1.5m0 2.25v2.25m9-4.5V1.5m0 2.25v2.25"/></svg>
              从此页拆分
            </button>
          </div>
          <!-- Secondary actions row -->
          <div class="px-3 pb-2.5 flex items-center gap-2">
            <button @click="setAsNextFirst" :disabled="selectedIdx < 0 || selectedIdx >= docs.length - 1"
              class="flex-1 inline-flex items-center justify-center gap-1 h-7 text-[10px] font-medium rounded-md border border-slate-200 text-slate-600 bg-white hover:bg-slate-50 disabled:opacity-30 transition-colors"
              title="将当前页设为下一件的首页">
              <svg class="h-3 w-3" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M13.5 4.5L21 12m0 0l-7.5 7.5M21 12H3"/></svg>
              移至后件
            </button>
            <button @click="markEscalate" :disabled="selectedIdx < 0"
              class="flex-1 inline-flex items-center justify-center gap-1 h-7 text-[10px] font-medium rounded-md border border-amber-200 text-amber-600 bg-amber-50/60 hover:bg-amber-100 disabled:opacity-30 transition-colors"
              title="标记为需要升级处理">
              <svg class="h-3 w-3" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3 3v1.5M3 21v-6m0 0l2.77-.693a9 9 0 016.208.682l.108.054a9 9 0 006.086.71l3.114-.732a48.524 48.524 0 01-.005-10.499l-3.11.732a9 9 0 01-6.085-.711l-.108-.054a9 9 0 00-6.208-.682L3 4.5M3 15V4.5"/></svg>
              标记升级
            </button>
          </div>
        </div>
      </aside>

      <!-- Center: page viewer -->
      <section class="min-w-0 flex-1 rounded-lg border border-slate-200 bg-white flex flex-col overflow-hidden min-h-0 shadow-sm">
        <div class="h-[62px] border-b border-slate-100 bg-white px-5 flex items-center justify-between gap-3 flex-shrink-0">
          <div class="min-w-0">
            <span class="inline-flex h-7 items-center rounded-t bg-blue-50 px-4 text-xs font-semibold text-blue-600">{{ currentImageViewLabel }}</span>
            <div class="mt-2 flex items-center gap-2 text-xs text-slate-500">
              <svg class="h-4 w-4 text-blue-500" fill="currentColor" viewBox="0 0 20 20"><path d="M4 3.5A1.5 1.5 0 0 1 5.5 2h5.38a1.5 1.5 0 0 1 1.06.44l3.62 3.62A1.5 1.5 0 0 1 16 7.12v9.38a1.5 1.5 0 0 1-1.5 1.5h-9A1.5 1.5 0 0 1 4 16.5v-13Z"/></svg>
              <span class="truncate text-slate-700">{{ selectedDocTitle }}</span>
              <span class="text-slate-300">·</span>
              <span class="tabular-nums">{{ currentPage }}/{{ totalPages }}</span>
            </div>
          </div>
          <div class="inline-flex rounded border border-slate-200 bg-white">
            <button type="button" class="h-8 px-3 text-xs font-medium transition-colors"
              :class="imageViewMode === 'preview' ? 'bg-blue-50 text-blue-600' : 'text-slate-500 hover:bg-slate-50'"
              @click="switchImageViewMode('preview')">校正预览</button>
            <button type="button" class="h-8 border-l border-slate-200 px-3 text-xs font-medium transition-colors"
              :disabled="!sourceImageUrl"
              :class="imageViewMode === 'source' ? 'bg-blue-50 text-blue-600' : 'text-slate-500 hover:bg-slate-50 disabled:opacity-40'"
              @click="switchImageViewMode('source')">原始扫描</button>
          </div>
        </div>

        <div ref="previewViewportRef" class="relative flex-1 min-h-0 overflow-auto overscroll-contain bg-white">
          <div class="flex min-h-full items-start justify-center px-3 pb-3 pt-3">
            <div v-if="pageImageUrl" class="relative inline-flex max-w-full overflow-hidden border border-slate-200 bg-white">
              <img ref="pageImageRef" :src="pageImageUrl" alt="页面预览" class="block select-none"
                :style="pageImageStyle"
                @load="handlePageImageLoad" />
              <div class="pointer-events-none absolute inset-0">
                <div v-for="block in pageOverlayItems" :key="block.id"
                  class="absolute border transition-all duration-200"
                  :class="overlayBoxClass(block)"
                  :style="boxStyleFromBbox(block.bbox)">
                  <span class="absolute -top-5 left-0 bg-blue-600 px-2 py-0.5 text-[10px] font-semibold text-white">
                    {{ officialBlockLabel(block) }}
                  </span>
                </div>
              </div>
            </div>
            <PdfViewer v-else-if="previewUrl && !pdfLoadFailed" :src="previewUrl" :page="currentPage" class="h-full w-full"
              @page-change="(p) => (currentPage = p)" @load-error="pdfLoadFailed = true" />
            <div v-else class="border border-dashed border-slate-300 bg-white px-8 py-10 text-sm text-[var(--gov-text-muted)]">暂无预览</div>
          </div>
        </div>
        <!-- Page nav toolbar — fixed at bottom, never overlaps content -->
        <div class="flex-shrink-0 border-t border-slate-200 bg-white/95 backdrop-blur">
          <div class="flex h-10 items-center justify-center gap-1 px-3">
            <button type="button" class="h-8 w-8 rounded-full text-slate-400 transition hover:bg-slate-50 hover:text-slate-700 disabled:opacity-30" :disabled="currentPage <= pageRange[0]" @click="goToPage(currentPage - 1)" aria-label="上一页">‹</button>
            <span class="mx-2 min-w-[64px] rounded border border-slate-200 bg-white px-3 py-1 text-center text-sm tabular-nums text-slate-700">{{ currentPage }}</span>
            <span class="px-1 text-sm text-slate-400">/</span>
            <span class="px-2 text-sm tabular-nums text-slate-600">{{ totalPages }}</span>
            <button type="button" class="h-8 w-8 rounded-full text-slate-400 transition hover:bg-slate-50 hover:text-slate-700 disabled:opacity-30" :disabled="currentPage >= pageRange[pageRange.length - 1]" @click="goToPage(currentPage + 1)" aria-label="下一页">›</button>
            <span class="mx-2 h-5 w-px bg-slate-200"></span>
            <span class="min-w-[56px] text-center text-xs font-medium tabular-nums text-slate-500">{{ previewScalePercent }}</span>
            <button type="button" class="h-8 w-8 rounded-full text-slate-500 transition hover:bg-slate-50 hover:text-slate-800" @click="changePreviewScale(-0.1)" aria-label="缩小">⌕</button>
            <button type="button" class="h-8 w-8 rounded-full text-slate-500 transition hover:bg-slate-50 hover:text-slate-800" @click="changePreviewScale(0.1)" aria-label="放大">⊕</button>
            <button type="button" class="h-8 w-8 rounded-full text-slate-500 transition hover:bg-slate-50 hover:text-slate-800" @click="resetPreviewScale" aria-label="重置缩放">↻</button>
          </div>
        </div>
      </section>

      <!-- Right: evidence & actions -->
      <aside class="min-w-[380px] flex-1 rounded-lg border border-slate-200 bg-white flex flex-col overflow-hidden min-h-0 shadow-sm">
        <!-- Tab bar -->
        <div class="h-[42px] border-b border-slate-100 bg-[#f3f6ff] px-4 flex items-center justify-between gap-3 flex-shrink-0">
          <div class="flex items-center gap-3 text-xs">
            <span class="text-slate-500">解析模型</span>
            <span class="font-medium text-blue-600">{{ currentEngineLabel }}</span>
            <span class="rounded bg-indigo-500 px-1.5 py-0.5 text-[10px] font-bold text-white">NEW</span>
          </div>
          <span class="text-slate-500">⌄</span>
        </div>

        <div class="h-[46px] border-b border-slate-100 bg-white px-4 flex items-center justify-between gap-2 flex-shrink-0">
          <div class="inline-flex items-center gap-1">
            <button v-for="tab in evidenceTabs" :key="tab.key" @click="activeTab = tab.key"
              class="h-8 px-3 text-[13px] font-medium transition-colors"
              :class="activeTab === tab.key
                ? 'bg-blue-50 text-blue-600'
                : 'text-slate-700 hover:bg-slate-50'">{{ tab.label }}</button>
          </div>
          <div class="flex items-center gap-4 text-slate-500">
            <span class="text-[11px]">{{ currentPageStructureSummary.region_count }} 区域</span>
            <button type="button" class="text-lg leading-none hover:text-slate-800" aria-label="解析设置">⌘</button>
            <button type="button" class="text-lg leading-none hover:text-slate-800" aria-label="刷新">↻</button>
            <button type="button" class="text-lg leading-none hover:text-slate-800" aria-label="下载">⇩</button>
          </div>
        </div>

        <div ref="analysisPanelRef" class="flex-1 min-h-0 overflow-y-auto overflow-x-hidden overscroll-contain bg-white">
          <!-- Tab: boundary evidence -->
          <div v-show="activeTab === 'boundary'" class="h-full min-h-0 bg-white">
            <div class="flex items-center justify-between border-b border-slate-100 px-5 py-3">
              <div>
                <p class="text-sm font-semibold text-slate-800">原始 JSON</p>
                <p class="mt-0.5 text-[11px] text-slate-400">当前页结构化结果与 OCR 原始数据。</p>
              </div>
              <button type="button" class="h-8 rounded-full border border-slate-200 bg-white px-3 text-[11px] font-semibold text-slate-600 shadow-sm hover:bg-slate-50" @click="copyCurrentPageJson">复制 JSON</button>
            </div>
            <div class="h-[calc(100%-61px)] overflow-auto px-5 py-4">
              <pre class="min-h-full whitespace-pre-wrap break-all rounded border border-slate-200 bg-slate-50 p-4 font-mono text-[12px] leading-6 text-slate-700">{{ currentPageJsonText }}</pre>
            </div>
          </div>

          <!-- Tab: structured OCR -->
          <div v-show="activeTab === 'ocr'" class="mx-auto w-full max-w-[780px] space-y-8 px-5 py-8 2xl:max-w-[840px]">
            <div v-if="currentEngineWarning" class="border border-amber-200 bg-amber-50 px-3 py-2 text-xs leading-relaxed text-amber-700">
              {{ currentEngineWarning }}
            </div>
            <div v-if="currentStructureStatusText" class="px-3 py-2 text-xs leading-relaxed border" :class="currentPageOcrError ? 'border-red-200 bg-red-50 text-red-700' : 'border-amber-200 bg-amber-50 text-amber-700'">
              {{ currentStructureStatusText }}
            </div>

            <section v-if="!isOcrOnlyMode && displayParsedResultItems.length" class="bg-white">
              <div class="mb-5 border-b border-slate-100 pb-3">
                <p class="text-sm font-semibold text-slate-800">文档结构还原</p>
                <p class="mt-0.5 text-[11px] text-slate-400">按原页位置重排标题、正文、表格与印章证据。</p>
              </div>
              <div class="space-y-3">
                <article v-for="item in displayParsedResultItems" :key="item._key" :ref="item.type === 'seal' ? (el) => setSealCardRef(item, el) : undefined"
                  class="relative rounded-lg border px-4 py-3 transition"
                  :class="selectedOcrBoxId === overlayTargetKey(item) || selectedOcrBoxId === item._key ? 'border-blue-200 bg-blue-50/60 shadow-sm' : 'border-transparent hover:bg-gray-50'"
                  @click="focusOcrBox(item, { scroll: false })">
                  <div v-if="showResultItemHeader(item)" class="mb-1.5 flex items-center justify-between">
                    <span class="inline-block rounded px-2 py-0.5 text-xs font-medium" :class="labelClass(item.type)">
                      {{ labelName(item.type) }}
                    </span>
                    <div class="flex items-center gap-1">
                      <button v-if="item.type !== 'seal'" type="button" class="rounded px-2 py-0.5 text-xs text-gray-500 transition hover:bg-white hover:text-blue-600" @click.stop="copyResultItem(item)">复制</button>
                      <button v-if="isTextCorrectable(item)" type="button" class="rounded px-2 py-0.5 text-xs text-gray-500 transition hover:bg-white hover:text-blue-600" @click.stop="startTextCorrection(item)">纠正</button>
                      <button type="button" class="rounded px-2 py-0.5 text-xs text-gray-500 transition hover:bg-white hover:text-blue-600" @click.stop="focusOcrBox(item)">定位区域</button>
                    </div>
                  </div>

                  <template v-if="isEditingItem(item)">
                    <div class="space-y-3">
                      <textarea :value="editingTextDraft" rows="5" class="w-full rounded-md border border-blue-200 bg-white px-3 py-2 text-sm leading-6 text-slate-800 outline-none ring-0 focus:border-blue-400" @input="editingTextDraft = $event.target.value" @click.stop @keydown.stop></textarea>
                      <div class="flex items-center justify-end gap-2">
                        <button type="button" class="rounded px-3 py-1 text-xs text-slate-500 transition hover:bg-white hover:text-slate-700" @click.stop="cancelTextCorrection">取消</button>
                        <button type="button" class="rounded bg-blue-600 px-3 py-1 text-xs font-medium text-white transition hover:bg-blue-700" @click.stop="saveTextCorrection(item)">保存</button>
                      </div>
                    </div>
                  </template>

                  <template v-else-if="item._renderMode === 'region_formatted_text'">
                    <div class="space-y-0.5">
                      <div v-for="line in item._displayLines" :key="line._key" class="rounded-md px-2 py-1" :style="ocrLineContainerStyle(line)">
                        <p class="whitespace-pre-wrap text-gray-800" :style="ocrLineTextStyle(line)">{{ line.content }}</p>
                      </div>
                    </div>
                  </template>

                  <div v-else-if="item.type === 'table'" class="overflow-x-auto">
                    <table v-if="normalizeTableRows(item.tableData).length" class="w-full table-auto border-collapse text-[12px]">
                      <tbody>
                        <tr v-for="(row, rowIndex) in normalizeTableRows(item.tableData)" :key="rowIndex" class="bg-white">
                          <td v-for="colIndex in tableColumnCount(item)" :key="colIndex"
                            class="border border-slate-300 px-3 py-3 align-top leading-relaxed text-slate-700">
                            {{ row[colIndex - 1] || '' }}
                          </td>
                        </tr>
                      </tbody>
                    </table>
                    <p v-else class="border border-emerald-500 px-3 py-3 text-sm leading-relaxed text-slate-700 whitespace-pre-wrap">{{ item.content || '表格结构未返回单元格，仅可定位区域。' }}</p>
                  </div>

                  <div v-else-if="item.type === 'seal'">
                    <div v-if="sealPreviewSrc(item)" class="mb-3 overflow-hidden rounded-lg border border-gray-200 bg-slate-50" :style="sealCropFrameStyle(item)">
                      <img v-if="!sealCropRect(item) && sealImageDataUrl(item)" :src="sealPreviewSrc(item)" alt="印章识别预览" class="pointer-events-none block h-auto w-full select-none object-contain" />
                      <img v-else :src="sealPreviewSrc(item)" alt="印章裁剪预览" class="pointer-events-none max-w-none select-none" :style="sealCropStyle(item)" />
                    </div>
                    <div v-else class="border border-dashed border-slate-200 bg-slate-50 px-3 py-8 text-center text-xs text-slate-500">
                      已识别到印章文字，等待模型返回更精确的印章坐标。
                    </div>
                    <div v-if="sealApiSource(item)" class="mb-1.5 flex items-center gap-1.5">
                      <span class="inline-block rounded bg-green-50 border border-green-200 px-1.5 py-0.5 text-[10px] text-green-700">{{ sealApiSource(item) }}</span>
                      <span v-if="item.raw?.seal_type || item.seal_type" class="text-[10px] text-slate-400">{{ item.raw?.seal_type || item.seal_type }}</span>
                    </div>
                    <p v-if="sealPrimaryText(item)" class="rounded-md bg-red-50 px-3 py-2 text-sm leading-6 text-red-700 font-medium">{{ sealPrimaryText(item) }}</p>
                    <template v-for="(text, textIndex) in sealTextList(item)" :key="textIndex">
                      <p v-if="text !== sealPrimaryText(item)" class="mt-1 whitespace-pre-wrap text-sm leading-6 text-gray-700">{{ text }}</p>
                    </template>
                    <div class="mt-3 flex items-center justify-end gap-2">
                      <button type="button" class="rounded px-2 py-0.5 text-xs text-gray-500 transition hover:bg-white hover:text-blue-600" @click.stop="copySealText(item)">复制</button>
                      <button type="button" class="rounded px-2 py-0.5 text-xs text-gray-500 transition hover:bg-white hover:text-blue-600" @click.stop="requestSealCorrection(item)">纠正</button>
                    </div>
                  </div>

                  <p v-else class="whitespace-pre-wrap text-sm leading-6 text-gray-700">{{ itemBodyText(item) || '（无文本）' }}</p>
                </article>
              </div>
            </section>

            <section v-if="isOcrOnlyMode" class="bg-white">
              <div class="mb-4 border-b border-slate-100 pb-3">
                <p class="text-sm font-semibold text-slate-800">OCR 行文本</p>
                <p class="mt-0.5 text-[11px] text-slate-400">当前页没有结构化区域，以下为纯文本识别结果。</p>
              </div>
              <pre class="whitespace-pre-wrap break-words text-sm leading-7 text-slate-800">{{ currentPageOcr || '（当前页无OCR文本）' }}</pre>
            </section>
          </div>
        </div>

        <!-- Action buttons -->
        <div class="border-t border-[var(--gov-border)] p-3 space-y-2 flex-shrink-0">
          <div v-if="opMsg" class="rounded-md border p-2 text-[11px]" :class="opMsg.ok ? 'border-green-200 bg-green-50 text-green-700' : 'border-red-200 bg-red-50 text-red-700'">
            {{ opMsg.text }}
          </div>

          <!-- 已完成的任务：只读提示 -->
          <div v-if="isTaskReadOnly" class="w-full rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-center">
            <div class="flex items-center justify-center gap-2 text-sm font-medium text-slate-500">
              <svg class="h-4 w-4 text-green-500" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
              此审核任务已{{ task?.status === 'rejected' ? '驳回' : '完成' }}，当前为只读模式
            </div>
          </div>

          <!-- 未完成的任务：可操作 -->
          <template v-else>
            <button v-if="selectedDoc && !selectedDoc._confirmed" @click="confirmDoc(selectedIdx)"
              class="w-full h-9 text-[13px] font-medium rounded-md border border-green-300 text-green-700 bg-green-50 hover:bg-green-100 transition-colors flex items-center justify-center gap-1.5">
              <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5"/></svg>
              确认本件边界
            </button>
            <div v-else-if="selectedDoc?._confirmed" class="w-full h-9 rounded-md bg-green-50 border border-green-200 flex items-center justify-center gap-1.5 text-[13px] text-green-600 font-medium">
              <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
              已确认
              <button @click="unconfirmDoc(selectedIdx)" class="text-[10px] text-green-500 hover:text-green-700 ml-1 underline">撤销</button>
            </div>

            <div class="flex gap-2">
              <button @click="submitStructure('approve')" :disabled="submitting || confirmedCount < docs.length"
                class="flex-1 h-9 text-[13px] font-semibold rounded-md bg-[var(--gov-primary)] text-white hover:bg-[var(--gov-primary-hover)] disabled:opacity-40 transition-colors">
                {{ submitting ? '提交中…' : '审核通过' }}
              </button>
              <button @click="openReject" class="h-9 px-3 text-[13px] rounded-md border border-red-200 text-red-600 hover:bg-red-50 transition-colors">
                驳回
              </button>
            </div>
            <p v-if="confirmedCount < docs.length" class="text-[10px] text-[var(--gov-text-muted)] text-center">
              请先确认所有件的边界后提交
            </p>
          </template>
        </div>
      </aside>
      </div>
      </div>
    </div>

    <ReworkModal v-model="showReworkModal" :record-id="selectedDoc?.id || selectedDoc?.doc_id || String(taskId)" @submitted="submitStructure('reject', $event)" />
  </AppShell>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppShell from '@/layouts/AppShell.vue'
import StatusBadge from '@/shared/components/StatusBadge.vue'
import PdfViewer from '@/shared/components/PdfViewer.vue'
import ReworkModal from '@/shared/components/ReworkModal.vue'
import { getReviewTask, listDocUnits, submitReview } from '@/api/archive'
import { formatRefreshTime } from '@/features/batches/progress'

const route = useRoute()
const router = useRouter()
const taskId = route.params.taskId

const task = ref(null)
const docs = ref([])
const selectedIdx = ref(0)
const currentPage = ref(1)
const loadError = ref('')
const submitting = ref(false)
const opMsg = ref(null)
const showReworkModal = ref(false)
const activeTab = ref('ocr')
const dragFrom = ref(-1)
const dragOverIdx = ref(-1)
const refreshing = ref(false)
const lastRefreshedAt = ref(null)
const hasLocalStructureChanges = ref(false)
const imageViewMode = ref('preview')
const pageImageRef = ref(null)
const previewViewportRef = ref(null)
const pageImageNaturalSize = ref({ width: 0, height: 0 })
const previewViewportWidth = ref(0)
const previewViewportHeight = ref(0)
const selectedOcrBoxId = ref('')
const analysisPanelRef = ref(null)
const sealCardRefs = new Map()
const previewScale = ref(1)
const textCorrections = ref({})
const editingTextKey = ref('')
const editingTextDraft = ref('')

const AUTO_REFRESH_MS = 10000
const ACTIVE_REVIEW_TASK_STATUSES = new Set(['pending', 'processing', 'human_review', 'claimed', 'running'])
const isTaskReadOnly = computed(() => {
  const s = (task.value?.status || '').toLowerCase()
  return s && !ACTIVE_REVIEW_TASK_STATUSES.has(s)
})
let structureRefreshTimer = null
let previewResizeObserver = null

const evidenceTabs = [
  { key: 'ocr', label: '文档解析' },
  { key: 'boundary', label: 'JSON' },
]

const selectedDoc = computed(() => docs.value[selectedIdx.value] || null)
const selectedDocTitle = computed(() => selectedDoc.value?.title || selectedDoc.value?.name || '未选择文档')
const previewUrl = computed(() => selectedDoc.value?.pdf_url || selectedDoc.value?.preview_url || null)
const totalPages = computed(() => Number(selectedDoc.value?.page_count || selectedDoc.value?.pages?.length || 1))
const pdfLoadFailed = ref(false)
const _currentPageEntry = computed(() => {
  const doc = selectedDoc.value
  if (!doc?.ocr_pages?.length) return null
  const start = Number(doc.start_page || 1)
  const localIdx = Math.max(0, Number(currentPage.value) - start)
  return doc.ocr_pages[localIdx] || doc.ocr_pages[0] || null
})
const previewImageUrl = computed(() => _currentPageEntry.value?.preview_image_url || _currentPageEntry.value?.previewImageUrl || _currentPageEntry.value?.image_url || null)
const sourceImageUrl = computed(() => _currentPageEntry.value?.source_image_url || _currentPageEntry.value?.sourceImageUrl || null)
const hasDistinctPreview = computed(() => Boolean(previewImageUrl.value && sourceImageUrl.value && previewImageUrl.value !== sourceImageUrl.value))
const pageImageUrl = computed(() => {
  if (imageViewMode.value === 'source' && sourceImageUrl.value) return sourceImageUrl.value
  // Structure overlays are stored in the original OCR/source image coordinate space.
  // Using the deskewed review preview here makes boxes drift because its geometry changes.
  return sourceImageUrl.value || previewImageUrl.value || null
})
const previewFitScale = computed(() => {
  const naturalWidth = Number(pageImageNaturalSize.value.width || 0)
  const naturalHeight = Number(pageImageNaturalSize.value.height || 0)
  const viewportWidth = Number(previewViewportWidth.value || 0)
  const viewportHeight = Number(previewViewportHeight.value || 0)
  if (!naturalWidth || !naturalHeight) return 1
  const widthFitScale = viewportWidth > 0 ? viewportWidth / naturalWidth : 1
  const heightFitScale = viewportHeight > 0 ? viewportHeight / naturalHeight : 1
  return Math.min(0.96, widthFitScale * 0.96, heightFitScale * 0.94)
})
const effectivePreviewScale = computed(() => previewFitScale.value * previewScale.value)
const pageImageStyle = computed(() => {
  const naturalW = pageImageNaturalSize.value.width
  const naturalH = pageImageNaturalSize.value.height
  const scale = effectivePreviewScale.value
  const viewportW = previewViewportWidth.value || 800
  const viewportH = previewViewportHeight.value || 600
  const scaledW = naturalW ? Math.round(naturalW * scale) : 0
  const scaledH = naturalH ? Math.round(naturalH * scale) : 0
  // Never exceed viewport width to prevent container blowout
  const finalW = scaledW ? Math.min(scaledW, viewportW) : 0
  const finalH = scaledH ? Math.min(scaledH, viewportH) : 0
  return {
    width: finalW ? `${finalW}px` : 'auto',
    height: finalH ? `${finalH}px` : 'auto',
    maxWidth: '100%',
    maxHeight: '100%',
    ...(pageImageRotation.value ? { transform: `rotate(${pageImageRotation.value}deg)`, transformOrigin: 'center center' } : {}),
  }
})
const previewScalePercent = computed(() => `${Math.round(effectivePreviewScale.value * 100)}%`)
const currentImageViewLabel = computed(() => imageViewMode.value === 'source' ? '原始扫描' : '校正预览')
const currentImageViewHint = computed(() =>
  imageViewMode.value === 'source'
    ? '展示原始扫描图。'
    : '结构框按原图坐标绘制，优先展示原图以保证定位准确。'
)
const pageImageRotation = computed(() => 0)
const confirmedCount = computed(() => docs.value.filter(d => d._confirmed).length)
const progressPercent = computed(() => docs.value.length ? Math.round((confirmedCount.value / docs.value.length) * 100) : 0)
const needAttentionCount = computed(() => docs.value.filter(d => (d.risk_level && d.risk_level !== 'none') || (docConfidence(d) != null && docConfidence(d) < 0.6)).length)
const hasUnconfirmedSafe = computed(() => docs.value.some(d => !d._confirmed && (!d.risk_level || d.risk_level === 'none') && (docConfidence(d) == null || docConfidence(d) >= 0.6)))
const autoRefreshEnabled = computed(() => {
  const status = String(task.value?.status || '').trim().toLowerCase()
  return ACTIVE_REVIEW_TASK_STATUSES.has(status) && !hasLocalStructureChanges.value
})
const refreshStatusText = computed(() => {
  const stamp = formatRefreshTime(lastRefreshedAt.value)
  if (hasLocalStructureChanges.value) {
    return stamp ? `${stamp} 更新 · 存在未提交的边界调整，已暂停自动刷新` : '存在未提交的边界调整，已暂停自动刷新'
  }
  if (autoRefreshEnabled.value) {
    return stamp ? `${stamp} 更新 · 结构审核页每10s自动刷新` : '结构审核页每10s自动刷新'
  }
  return stamp ? `${stamp} 更新` : ''
})

const currentPageLines = computed(() => normalizeOcrLines(_currentPageEntry.value?.lines || _currentPageEntry.value?.ocr_lines || []))
const pageStructuredBlocks = computed(() => normalizeStructuredBlocksFromPage(_currentPageEntry.value))
const tableStructuredBlocks = computed(() => pageStructuredBlocks.value.filter((block) => block.type === 'table'))
const sealStructuredBlocks = computed(() => pageStructuredBlocks.value.filter((block) => block.type === 'seal'))
const textStructuredBlocks = computed(() => pageStructuredBlocks.value.filter((block) => block.type !== 'table' && block.type !== 'seal'))
const parsedResultItems = computed(() => buildPageItems(_currentPageEntry.value, Math.max(0, currentPage.value - 1)))
const parsedResultItemsByKey = computed(() => {
  const mapped = new Map()
  parsedResultItems.value.forEach((item) => mapped.set(overlayTargetKey(item), item))
  return mapped
})
const displayParsedResultItems = computed(() => applyTextCorrections(parsedResultItems.value))
const currentPageStructureSummary = computed(() => {
  const raw = _currentPageEntry.value?.structure_summary || _currentPageEntry.value?.structureSummary || {}
  const selectedMode = raw.selected_mode || raw.selectedMode || _currentPageEntry.value?.selected_mode || _currentPageEntry.value?.layout_type || (pageStructuredBlocks.value.length ? 'layout' : 'ocr_only')
  return {
    region_count: Number(raw.region_count ?? raw.regionCount ?? pageStructuredBlocks.value.length) || 0,
    table_count: Number(raw.table_count ?? raw.tableCount ?? tableStructuredBlocks.value.length) || 0,
    seal_count: Number(raw.seal_count ?? raw.sealCount ?? sealStructuredBlocks.value.length) || 0,
    line_count: Number(raw.line_count ?? raw.lineCount ?? currentPageLines.value.length) || 0,
    selected_mode: selectedMode,
  }
})
const isOcrOnlyMode = computed(() => String(currentPageStructureSummary.value.selected_mode || '').toLowerCase() === 'ocr_only' || (!pageStructuredBlocks.value.length && currentPageLines.value.length > 0))
const currentPageOcrError = computed(() => {
  const blocks = _currentPageEntry.value?.ocr_blocks_json || _currentPageEntry.value?.ocr_blocks || {}
  if (blocks.error) return blocks.warning || blocks.error
  return ''
})
const currentStructureStatusText = computed(() => {
  if (currentPageOcrError.value) return `OCR 失败：${currentPageOcrError.value}`
  if (isOcrOnlyMode.value) return '当前页未产出结构化结果，仅展示 OCR 行文本'
  if (!pageStructuredBlocks.value.length) return '当前页暂无可定位的结构化区域'
  return ''
})
const selectedParsedItem = computed(() => displayParsedResultItems.value.find((item) => overlayTargetKey(item) === selectedOcrBoxId.value || item._key === selectedOcrBoxId.value || item.id === selectedOcrBoxId.value) || null)
const primaryParsedItem = computed(() => displayParsedResultItems.value[0] || null)
const pageOverlayItems = computed(() => {
  if (!pageImageUrl.value || !selectedParsedItem.value) return []
  if (imageViewMode.value === 'source') return []
  return buildPreviewOverlayItems(selectedParsedItem.value)
})
const currentPageTextCorrections = computed(() => {
  const docKey = getDocKey(selectedDoc.value)
  const pageNo = Number(_currentPageEntry.value?.page_no || currentPage.value || 1)
  return Object.values(textCorrections.value).filter((entry) => entry?.doc_key === docKey && Number(entry?.page_no || 0) === pageNo)
})
const currentPageJsonPayload = computed(() => {
  const entry = _currentPageEntry.value || {}
  return entry.ocr_blocks_json || entry.ocr_blocks || {
    page_no: entry.page_no || entry.page || currentPage.value,
    rotation: entry.rotation || 0,
    layout_type: entry.layout_type || null,
    structure_summary: currentPageStructureSummary.value,
    image_url: entry.image_url || null,
    preview_image_url: entry.preview_image_url || null,
    source_image_url: entry.source_image_url || null,
    regions: entry.regions || [],
    lines: entry.lines || [],
  }
})
const currentPageJsonText = computed(() => JSON.stringify(currentPageJsonPayload.value, null, 2))
const currentEngineMode = computed(() => String(currentPageJsonPayload.value?.mode || currentPageJsonPayload.value?._ocr_web_meta?.mode || '').trim().toLowerCase())
const currentEngineFallbackMode = computed(() => String(currentPageJsonPayload.value?.fallback_mode || currentPageJsonPayload.value?._ocr_web_meta?.fallback_mode || '').trim().toLowerCase())
const currentEngineWarning = computed(() => String(currentPageJsonPayload.value?.warning || currentPageJsonPayload.value?._ocr_web_meta?.warning || '').trim())
const currentEngineLabel = computed(() => {
  if (currentEngineMode.value === 'baidu_vl' || currentEngineMode.value === 'vl') {
    return currentEngineFallbackMode.value === 'ocr'
      ? 'PaddleOCR-VL-1.5 → 纯 OCR'
      : currentEngineFallbackMode.value === 'layout'
        ? 'PaddleOCR-VL-1.5 → Layout'
        : 'PaddleOCR-VL-1.5'
  }
  if (currentEngineMode.value === 'layout' || currentEngineFallbackMode.value === 'layout') return 'Layout'
  if (currentEngineMode.value === 'ocr' || currentEngineFallbackMode.value === 'ocr') return '纯 OCR'
  return '未识别'
})

const pageRange = computed(() => {
  const start = Number(selectedDoc.value?.start_page || 1)
  return Array.from({ length: totalPages.value }, (_, i) => start + i)
})

const currentEvidence = computed(() => {
  const ev = task.value?.evidence || selectedDoc.value?.evidence || {}
  const cands = selectedDoc.value?.candidates || selectedDoc.value?.field_candidates || {}
  return {
    boundary_reason: ev.boundary_reason || ev.reason || selectedDoc.value?.boundary_reason || null,
    confidence: ev.confidence ?? selectedDoc.value?.confidence ?? task.value?.confidence ?? null,
    title_candidates: cands.title?.values || (Array.isArray(cands.title) ? cands.title : []),
    date_candidates: cands.date?.values || (Array.isArray(cands.date) ? cands.date : []),
  }
})

const confPercent = computed(() => {
  const c = currentEvidence.value.confidence
  return c != null ? Math.round(c * 100) : 0
})

const currentPageOcr = computed(() => {
  const entry = _currentPageEntry.value
  if (entry?.text || entry?.ocr_text || entry?.content) return entry.text || entry.ocr_text || entry.content
  if (currentPageLines.value.length) return currentPageLines.value.map((line) => line.text).filter(Boolean).join('\n')
  const pages = selectedDoc.value?.ocr_pages || selectedDoc.value?.pages || []
  if (!Array.isArray(pages)) return ''
  const p = pages.find(pg => Number(pg.page_no || pg.page || pg.index) === Number(currentPage.value))
  return p?.text || ''
})

function normalizeOcrLines(lines) {
  if (!Array.isArray(lines)) return []
  return lines.map((line, index) => {
    if (typeof line === 'string') return { id: `line_${index}`, text: line, confidence: null }
    return {
      id: String(line.id || line.line_id || `line_${index}`),
      text: String(line.text || line.content || line.words || '').trim(),
      confidence: line.confidence ?? line.score ?? null,
      bbox: normalizeBbox(extractRawBbox(line)),
    }
  }).filter((line) => line.text)
}

function normalizeRegionType(region = {}) {
  const raw = String(region.type || region.region_type || region.layout_type || region.category || '').toLowerCase()
  if (raw.includes('table') || raw.includes('表')) return 'table'
  if (raw.includes('seal') || raw.includes('stamp') || raw.includes('印章') || raw.includes('归档章')) return 'seal'
  if (raw.includes('title') || raw.includes('标题')) return 'title'
  if (raw.includes('image') || raw.includes('figure') || raw.includes('chart') || raw.includes('图片') || raw.includes('图像') || raw.includes('图表')) {
    return 'image'
  }
  return 'text'
}

function normalizeStructuredBlock(region = {}, index = 0) {
  const type = normalizeRegionType(region)
  const tableData = region.table_data || region.tableData || region.table || null
  const lines = normalizeOcrLines(region.lines || region.region_lines || region.ocr_lines || [])
  const content = extractRegionText(region, lines)
  const bbox = normalizeBbox(region.layout_bbox || extractRawBbox(region))
  if (!content && !tableData && !bbox) return null
  return {
    raw: region,
    id: String(region.id || region.region_id || `${type}_${index}`),
    index,
    type,
    label: region.label || region.name || (type === 'table' ? '表格' : type === 'seal' ? '印章' : type === 'title' ? '标题' : '正文'),
    confidence: region.confidence ?? region.score ?? region.probability ?? null,
    content,
    tableData,
    lines,
    layout_bbox: Array.isArray(region.layout_bbox) ? region.layout_bbox : [],
    bbox,
  }
}

function normalizeStructuredBlocksFromPage(page) {
  const regions = Array.isArray(page?.regions) ? page.regions : []
  return regions.map((region, index) => normalizeStructuredBlock(region, index)).filter(Boolean)
}

function shouldDisplayStructuredBlock(block) {
  if (!block) return false
  const text = String(block.content || '').trim()
  const hasLines = Array.isArray(block.lines) && block.lines.some((line) => String(line?.text || '').trim())
  if (block.type === 'table') {
    return Boolean(block.tableData || text)
  }
  if (block.type === 'seal') {
    return Boolean(text || hasLines || block.raw?.seal_image_b64 || block.seal_image_b64)
  }
  if (!text && !hasLines) {
    return false
  }
  return true
}

function extractRegionText(region = {}, lines = []) {
  const direct = region.content || region.text || region.value || region.words
  if (direct) return String(direct).trim()
  if (Array.isArray(region.texts)) return region.texts.map((item) => typeof item === 'string' ? item : item?.text || item?.content || '').filter(Boolean).join('\n')
  if (lines.length) return lines.map((line) => line.text).filter(Boolean).join('\n')
  return ''
}

function extractRawBbox(item = {}) {
  if (!item || typeof item !== 'object') return null
  return item.layout_bbox
    || item.bbox
    || item.box
    || item.position
    || item.bounds
    || item.bound
    || item.bounding_box
    || item.boundingBox
    || item.rect
    || item.rectangle
    || item.location
    || item.coordinates
    || item.points
    || item.polygon
    || item.poly
    || item.quad
    || item.seal_bbox
    || item.sealBox
    || item.text_bbox
    || item.textBox
    || item?.seal?.bbox
    || item?.seal?.box
    || null
}

function normalizeBbox(raw) {
  if (!raw) return null
  if (Array.isArray(raw) && raw.length >= 2 && Array.isArray(raw[0])) {
    const points = raw
      .map((point) => Array.isArray(point) ? { x: Number(point[0]), y: Number(point[1]) } : { x: Number(point?.x), y: Number(point?.y) })
      .filter((point) => Number.isFinite(point.x) && Number.isFinite(point.y))
    if (points.length >= 2) {
      const xs = points.map((point) => point.x)
      const ys = points.map((point) => point.y)
      const left = Math.min(...xs)
      const top = Math.min(...ys)
      const right = Math.max(...xs)
      const bottom = Math.max(...ys)
      return { x: left, y: top, width: Math.max(0, right - left), height: Math.max(0, bottom - top) }
    }
  }
  if (Array.isArray(raw) && raw.length >= 4) {
    const nums = raw.slice(0, 4).map(Number)
    if (nums.some((num) => !Number.isFinite(num))) return null
    const [x1, y1, x2, y2] = nums
    if (x2 > x1 && y2 > y1) return { x: x1, y: y1, width: x2 - x1, height: y2 - y1 }
    return { x: x1, y: y1, width: Math.max(0, x2), height: Math.max(0, y2) }
  }
  if (typeof raw === 'object') {
    const nested = raw.bbox || raw.box || raw.points || raw.polygon || raw.poly || raw.coordinates || raw.rect || raw.rectangle
    if (nested && nested !== raw) {
      const normalized = normalizeBbox(nested)
      if (normalized) return normalized
    }
    const x = Number(raw.x ?? raw.left ?? raw.x1 ?? raw.min_x)
    const y = Number(raw.y ?? raw.top ?? raw.y1 ?? raw.min_y)
    const width = raw.width ?? raw.w
    const height = raw.height ?? raw.h
    if (Number.isFinite(x) && Number.isFinite(y) && Number.isFinite(Number(width)) && Number.isFinite(Number(height))) {
      return { x, y, width: Number(width), height: Number(height) }
    }
    const right = Number(raw.right ?? raw.x2 ?? raw.max_x)
    const bottom = Number(raw.bottom ?? raw.y2 ?? raw.max_y)
    if (Number.isFinite(x) && Number.isFinite(y) && Number.isFinite(right) && Number.isFinite(bottom)) {
      return { x, y, width: Math.max(0, right - x), height: Math.max(0, bottom - y) }
    }
  }
  return null
}

function clamp(num, min = 0, max = 100) {
  return Math.min(max, Math.max(min, Number(num) || 0))
}

function bboxToPercentRect(bbox, expand = 0) {
  if (!bbox) return null
  const values = [bbox.x, bbox.y, bbox.width, bbox.height].map(Number)
  if (values.some((value) => !Number.isFinite(value))) return null
  let [x, y, width, height] = values
  const maxValue = Math.max(Math.abs(x), Math.abs(y), Math.abs(width), Math.abs(height), Math.abs(x + width), Math.abs(y + height))
  // Use OCR image dimensions (stored alongside OCR results) for accurate coord mapping
  const ocrMeta = _currentPageEntry.value?.ocr_blocks_json || _currentPageEntry.value?.ocr_blocks || {}
  const refWidth = Number(ocrMeta.ocr_image_width) || pageImageNaturalSize.value.width
  const refHeight = Number(ocrMeta.ocr_image_height) || pageImageNaturalSize.value.height
  if (maxValue <= 1.2) {
    x *= 100; y *= 100; width *= 100; height *= 100
  } else if (refWidth > 0 && refHeight > 0) {
    x = (x / refWidth) * 100
    y = (y / refHeight) * 100
    width = (width / refWidth) * 100
    height = (height / refHeight) * 100
  } else if (maxValue > 100) {
    return null
  }
  const padX = expand ? Math.max(width * expand, refWidth ? (18 / refWidth) * 100 : 2) : 0
  const padY = expand ? Math.max(height * expand, refHeight ? (18 / refHeight) * 100 : 2) : 0
  const left = clamp(x - padX)
  const top = clamp(y - padY)
  const right = clamp(x + width + padX)
  const bottom = clamp(y + height + padY)
  return { x: left, y: top, width: Math.max(0.5, right - left), height: Math.max(0.5, bottom - top) }
}

function blockSortRect(block) {
  const bbox = effectiveBlockBbox(block)
  if (!bbox) return null
  const values = [bbox.x, bbox.y, bbox.width, bbox.height].map(Number)
  if (values.some((value) => !Number.isFinite(value))) return null
  let [x, y, width, height] = values
  const maxValue = Math.max(Math.abs(x), Math.abs(y), Math.abs(width), Math.abs(height), Math.abs(x + width), Math.abs(y + height))
  if (maxValue <= 1.2) {
    x *= 100; y *= 100; width *= 100; height *= 100
  } else if (pageImageNaturalSize.value.width > 0 && pageImageNaturalSize.value.height > 0 && maxValue > 100) {
    x = (x / pageImageNaturalSize.value.width) * 100
    y = (y / pageImageNaturalSize.value.height) * 100
    width = (width / pageImageNaturalSize.value.width) * 100
    height = (height / pageImageNaturalSize.value.height) * 100
  }
  return { x, y, width, height }
}

function compareBlocksByDocumentOrder(a, b) {
  const ra = blockSortRect(a)
  const rb = blockSortRect(b)
  if (ra && rb) {
    const yDelta = ra.y - rb.y
    if (Math.abs(yDelta) > 3) return yDelta
    const xDelta = ra.x - rb.x
    if (Math.abs(xDelta) > 3) return xDelta
  }
  if (ra && !rb) return -1
  if (!ra && rb) return 1
  return Number(a?.index || 0) - Number(b?.index || 0)
}

function blockDisplayRect(block) {
  const rect = blockSortRect(block)
  if (!rect) return []
  return [rect.x, rect.y, rect.x + rect.width, rect.y + rect.height]
}

function correctionKeyForItem(item, docKey = getDocKey(selectedDoc.value), pageNo = Number(_currentPageEntry.value?.page_no || currentPage.value || 1)) {
  return `${docKey}::${pageNo}::${overlayTargetKey(item)}`
}

function textCorrectionForItem(item) {
  return textCorrections.value[correctionKeyForItem(item)] || null
}

function applyTextCorrections(items) {
  return (items || []).map((item) => {
    const correction = textCorrectionForItem(item)
    if (!correction || !isTextCorrectable(item)) return item
    return {
      ...item,
      content: correction.text,
      lines: [],
      _renderMode: '',
      _displayLines: [],
    }
  })
}

function mergeRects(leftRect, rightRect) {
  if (!Array.isArray(leftRect) || leftRect.length < 4) return Array.isArray(rightRect) ? [...rightRect] : []
  if (!Array.isArray(rightRect) || rightRect.length < 4) return [...leftRect]
  return [
    Math.min(Number(leftRect[0]) || 0, Number(rightRect[0]) || 0),
    Math.min(Number(leftRect[1]) || 0, Number(rightRect[1]) || 0),
    Math.max(Number(leftRect[2]) || 0, Number(rightRect[2]) || 0),
    Math.max(Number(leftRect[3]) || 0, Number(rightRect[3]) || 0),
  ]
}

function isStructuredTextType(type) {
  return !['table', 'seal', 'figure', 'image', 'chart'].includes(String(type || 'text'))
}

function isPlainTextDisplayType(type) {
  return ['text', 'paragraph', 'number'].includes(String(type || 'text'))
}

function isTextCorrectable(item) {
  return isStructuredTextType(item?.type)
}

function normalizedBlockLines(block) {
  if (Array.isArray(block?.lines) && block.lines.length) return block.lines
  const rect = blockDisplayRect(block)
  const content = String(block?.content || '').trim()
  if (!content || rect.length < 4) return []
  return [{
    id: `${block?.id || 'block'}-line-0`,
    text: content,
    confidence: block?.confidence ?? null,
    bbox: { x: rect[0], y: rect[1], width: rect[2] - rect[0], height: rect[3] - rect[1] },
  }]
}

function compactText(value) {
  return String(value || '').trim().replace(/\s+/g, '')
}

function mergeBlockContents(blocks) {
  const lines = []
  for (const block of blocks) {
    const parts = String(block?.content || '')
      .split(/\n+/)
      .map((line) => line.trim())
      .filter(Boolean)
    for (const part of parts) {
      if (!lines.length || lines[lines.length - 1] !== part) lines.push(part)
    }
  }
  return lines.join('\n')
}

function shouldMergeTextBlocks(previousBlock, currentBlock) {
  if (!previousBlock || !currentBlock) return false
  if (!isPlainTextDisplayType(previousBlock.type) || !isPlainTextDisplayType(currentBlock.type)) return false

  const previousRect = blockDisplayRect(previousBlock)
  const currentRect = blockDisplayRect(currentBlock)
  if (previousRect.length < 4 || currentRect.length < 4) return false

  const previousHeight = Math.max(1, previousRect[3] - previousRect[1])
  const currentHeight = Math.max(1, currentRect[3] - currentRect[1])
  const gap = currentRect[1] - previousRect[3]
  if (gap < -4 || gap > Math.max(10, Math.min(previousHeight, currentHeight) * 0.6)) return false

  const previousWidth = Math.max(1, previousRect[2] - previousRect[0])
  const currentWidth = Math.max(1, currentRect[2] - currentRect[0])
  const overlapWidth = Math.max(0, Math.min(previousRect[2], currentRect[2]) - Math.max(previousRect[0], currentRect[0]))
  const horizontalOverlap = overlapWidth / Math.min(previousWidth, currentWidth)
  const leftDiff = Math.abs(previousRect[0] - currentRect[0])
  if (horizontalOverlap < 0.55 && leftDiff > Math.max(previousHeight, currentHeight) * 1.2 + 8) return false

  const previousText = String(previousBlock?.content || '').trim()
  const currentText = String(currentBlock?.content || '').trim()
  if (!previousText || !currentText) return false

  const hasContinuationCue = /[，。、：；]$/.test(previousText) || /^[，。、：；.,;]/.test(currentText)
  const longLine = compactText(previousText).length >= 18 || compactText(currentText).length >= 18
  const narrowGap = gap <= Math.max(6, Math.min(previousHeight, currentHeight) * 0.35)
  const alignedBand = leftDiff <= Math.max(14, Math.min(previousHeight, currentHeight) * 1.1)
  return alignedBand && (hasContinuationCue || (longLine && narrowGap) || (horizontalOverlap >= 0.86 && narrowGap))
}

function mergeDisplayBlocks(blocks) {
  if (!Array.isArray(blocks) || !blocks.length) return []
  const merged = []
  for (const block of blocks) {
    const normalized = {
      ...block,
      _previewBoxes: Array.isArray(block?._previewBoxes) ? [...block._previewBoxes] : [effectiveBlockBbox(block)].filter(Boolean),
      _sourceIds: Array.isArray(block?._sourceIds) ? [...block._sourceIds] : [block?.id].filter(Boolean),
    }
    const previous = merged[merged.length - 1]
    if (shouldMergeTextBlocks(previous, normalized)) {
      previous.content = mergeBlockContents([previous, normalized])
      const mergedRect = mergeRects(blockDisplayRect(previous), blockDisplayRect(normalized))
      if (mergedRect.length >= 4) {
        previous.bbox = {
          x: mergedRect[0],
          y: mergedRect[1],
          width: mergedRect[2] - mergedRect[0],
          height: mergedRect[3] - mergedRect[1],
        }
      }
      previous.lines = [...normalizedBlockLines(previous), ...normalizedBlockLines(normalized)]
      previous._previewBoxes = [...previous._previewBoxes, ...normalized._previewBoxes]
      previous._sourceIds = [...new Set([...previous._sourceIds, ...normalized._sourceIds])]
      continue
    }
    merged.push(normalized)
  }
  return merged
}

function lineDisplayRect(line) {
  const bbox = normalizeBbox(line?.bbox || null)
  if (!bbox) return []
  const values = [bbox.x, bbox.y, bbox.width, bbox.height].map(Number)
  if (values.some((value) => !Number.isFinite(value))) return []
  let [x, y, width, height] = values
  const maxValue = Math.max(Math.abs(x), Math.abs(y), Math.abs(width), Math.abs(height), Math.abs(x + width), Math.abs(y + height))
  if (maxValue <= 1.2) {
    x *= 100
    y *= 100
    width *= 100
    height *= 100
  } else if (pageImageNaturalSize.value.width > 0 && pageImageNaturalSize.value.height > 0 && maxValue > 100) {
    x = (x / pageImageNaturalSize.value.width) * 100
    y = (y / pageImageNaturalSize.value.height) * 100
    width = (width / pageImageNaturalSize.value.width) * 100
    height = (height / pageImageNaturalSize.value.height) * 100
  }
  return [x, y, x + width, y + height]
}

function buildFormattedLineItems(rawLines, options = {}) {
  const { keyPrefix = 'line', pageIndex = 0, baseRect = [] } = options
  const baseRectValue = Array.isArray(baseRect) && baseRect.length >= 4
    ? baseRect.slice(0, 4).map((value) => Number(value) || 0)
    : []

  const normalizedLines = (rawLines || []).map((line, lineIndex) => {
    const rect = lineDisplayRect(line)
    return {
      type: 'text',
      content: line.text || '',
      bbox: line.bbox || null,
      _key: `${keyPrefix}-${lineIndex}`,
      _pageIdx: pageIndex,
      _lineIdx: lineIndex,
      _rect: rect,
    }
  }).filter((line) => line.content)

  const lines = [...normalizedLines].sort((a, b) => {
    const ay = a._rect[1] ?? 0
    const by = b._rect[1] ?? 0
    if (Math.abs(ay - by) > 4) return ay - by
    const ax = a._rect[0] ?? 0
    const bx = b._rect[0] ?? 0
    return ax - bx
  })

  const rects = lines.map((line) => line._rect).filter((rect) => rect.length >= 4)
  if (!rects.length) {
    return lines.map((line) => ({
      ...line,
      _renderMode: 'ocr_line',
      _paddingLeftPercent: 0,
      _paddingRightPercent: 0,
      _marginTopPx: 4,
      _textAlign: 'left',
      _fontSizePx: 16,
      _fontWeight: 400,
      _lineHeight: 1.8,
    }))
  }

  const pageLeft = baseRectValue.length ? baseRectValue[0] : Math.min(...rects.map((rect) => rect[0]))
  const pageTop = baseRectValue.length ? baseRectValue[1] : Math.min(...rects.map((rect) => rect[1]))
  const pageRight = baseRectValue.length ? Math.max(baseRectValue[2], ...rects.map((rect) => rect[2])) : Math.max(...rects.map((rect) => rect[2]))
  const pageWidth = Math.max(1, pageRight - pageLeft)
  const avgHeight = rects.reduce((sum, rect) => sum + Math.max(1, rect[3] - rect[1]), 0) / rects.length

  let prevBottom = baseRectValue.length ? baseRectValue[1] : pageTop
  return lines.map((line, index) => {
    const rect = line._rect
    if (rect.length < 4) {
      return {
        ...line,
        _renderMode: 'ocr_line',
        _paddingLeftPercent: 0,
        _paddingRightPercent: 0,
        _marginTopPx: index === 0 ? 0 : 6,
        _textAlign: 'left',
        _fontSizePx: 16,
        _fontWeight: 400,
        _lineHeight: 1.8,
      }
    }

    const [x1, y1, x2, y2] = rect
    const width = Math.max(1, x2 - x1)
    const height = Math.max(1, y2 - y1)
    const leftRatio = Math.max(0, (x1 - pageLeft) / pageWidth)
    const rightRatio = Math.max(0, (pageRight - x2) / pageWidth)
    const widthRatio = width / pageWidth
    const centerRatio = ((x1 + x2) / 2 - pageLeft) / pageWidth
    const centered = Math.abs(centerRatio - 0.5) < 0.1 && widthRatio < 0.72 && leftRatio > 0.12 && rightRatio > 0.12
    const titleLike = centered || height > avgHeight * 1.18
    const gap = index === 0 ? 0 : Math.max(0, y1 - prevBottom)
    prevBottom = y2

    return {
      ...line,
      _renderMode: 'ocr_line',
      _paddingLeftPercent: centered ? 0 : Math.min(18, leftRatio * 36),
      _paddingRightPercent: centered ? 0 : Math.min(12, rightRatio * 18),
      _marginTopPx: index === 0 ? 0 : Math.min(26, gap * 0.5 + (gap > avgHeight * 0.9 ? 6 : 2)),
      _textAlign: centered ? 'center' : 'left',
      _fontSizePx: Math.max(15, Math.min(titleLike ? 24 : 18, height * (titleLike ? 1.1 : 0.95))),
      _fontWeight: titleLike ? 600 : 400,
      _lineHeight: titleLike ? 1.7 : 1.85,
    }
  })
}

function buildOcrLineItems(page, pageIndex) {
  return buildFormattedLineItems(normalizeOcrLines(page?.lines || page?.ocr_lines || []), {
    keyPrefix: `page-${pageIndex}-line`,
    pageIndex,
  })
}

function buildPageItems(page, pageIndex) {
  const blocks = normalizeStructuredBlocksFromPage(page).filter(shouldDisplayStructuredBlock)
  if (blocks.length) {
    return mergeDisplayBlocks([...blocks].sort(compareBlocksByDocumentOrder)).map((block, regionIndex) => {
      const shouldFormatRegionText = isStructuredTextType(block.type) && !isPlainTextDisplayType(block.type)
      const displayLines = shouldFormatRegionText
        ? buildFormattedLineItems(normalizedBlockLines(block), {
            keyPrefix: `page-${pageIndex}-region-${regionIndex}-line`,
            pageIndex,
            baseRect: blockDisplayRect(block),
          })
        : []

      // Validate: if displayLines text diverges too much from block.content, fall back to plain text
      const contentText = String(block.content || '').replace(/\s+/g, '')
      let useFormatted = shouldFormatRegionText && displayLines.length > 0
      if (useFormatted && contentText) {
        const linesText = displayLines.map(l => String(l?.content || '')).join('').replace(/\s+/g, '')
        // If the lines text shares less than half of the content chars, they are out of sync
        if (linesText && contentText.length > 0) {
          const overlap = [...contentText].filter(c => linesText.includes(c)).length
          if (overlap < contentText.length * 0.4) useFormatted = false
        }
      }

      return {
        ...block,
        _key: String(block.id || `page-${pageIndex}-region-${regionIndex}`),
        _pageIdx: pageIndex,
        _regionIdx: regionIndex,
        _renderMode: useFormatted ? 'region_formatted_text' : '',
        _displayLines: useFormatted ? displayLines : [],
      }
    })
  }
  return buildOcrLineItems(page, pageIndex)
}

function overlayTargetKey(item) {
  return item?._targetKey || item?._key || item?.id
}

function buildPreviewOverlayItems(item) {
  const previewBoxes = Array.isArray(item?._previewBoxes) && item._previewBoxes.length
    ? item._previewBoxes
    : [effectiveBlockBbox(item)].filter(Boolean)
  return previewBoxes.map((bbox, index) => ({
    id: `${overlayTargetKey(item)}-preview-${index}`,
    label: officialBlockLabel(item),
    type: item.type,
    bbox,
  }))
}

function effectiveBlockBbox(block) {
  return block?.bbox || null
}

function withEffectiveBbox(block) {
  if (!block) return block
  return { ...block, bbox: effectiveBlockBbox(block) }
}

function boxStyleFromBbox(bbox) {
  const rect = bboxToPercentRect(bbox)
  if (!rect) return { display: 'none' }
  return { left: `${rect.x}%`, top: `${rect.y}%`, width: `${rect.width}%`, height: `${rect.height}%` }
}

function overlayBoxClass(block) {
  if (block?.type === 'seal') return 'border-rose-500 bg-rose-500/5'
  return 'border-blue-600 bg-blue-500/5'
}

function officialBlockLabel(block) {
  if (block?.type === 'table') return '表格'
  if (block?.type === 'seal') return '印章'
  if (block?.type === 'title') return '标题'
  return '文本'
}

function labelName(type) {
  return {
    title: '标题',
    doc_title: '文档标题',
    paragraph_title: '段落标题',
    table: '表格',
    seal: '印章',
    figure: '图片',
    image: '图片',
    chart: '图表',
    text: '文本',
    other_text: '文本',
    paragraph: '文本',
    number: '文本',
    header: '页眉',
    footer: '页脚',
  }[type] || type
}

function labelClass(type) {
  if (type === 'table') return 'bg-orange-100 text-orange-700'
  if (type === 'seal') return 'bg-red-100 text-red-700'
  if (['title', 'doc_title', 'paragraph_title'].includes(type)) return 'bg-blue-600 text-white'
  if (['figure', 'image', 'chart'].includes(type)) return 'bg-pink-100 text-pink-700'
  return 'bg-gray-100 text-gray-600'
}

function showResultItemHeader(item) {
  if (!isPlainTextDisplayType(item?.type)) return true
  return selectedOcrBoxId.value === overlayTargetKey(item)
}

function blockConfidenceText(block) {
  const value = Number(block?.confidence)
  return Number.isFinite(value) ? `${Math.round(value * 100)}%` : ''
}

function ocrLineContainerStyle(item) {
  return {
    marginTop: `${item._marginTopPx || 0}px`,
    paddingLeft: `${item._paddingLeftPercent || 0}%`,
    paddingRight: `${item._paddingRightPercent || 0}%`,
  }
}

function ocrLineTextStyle(item) {
  return {
    textAlign: item._textAlign || 'left',
    fontSize: `${item._fontSizePx || 16}px`,
    fontWeight: item._fontWeight || 400,
    lineHeight: item._lineHeight || 1.8,
    letterSpacing: item._fontWeight >= 600 ? '0.01em' : '0',
  }
}

function normalizeSealDisplayContent(content) {
  const lines = String(content || '')
    .split(/\n+/)
    .map((line) => line.trim())
    .filter(Boolean)
  if (!lines.length) return ''
  const joined = lines.join('\n')
  if (lines.length > 4) return ''
  if (joined.length > 48 && /[，。、；：]/.test(joined)) return ''
  return joined
}

function sealDisplayText(item) {
  const direct = normalizeSealDisplayContent(item?.content)
  if (direct) return direct
  return normalizeSealDisplayContent(
    normalizedBlockLines(item)
      .map((line) => String(line?.text || '').trim())
      .filter(Boolean)
      .join('\n')
  )
}

function itemBodyText(item) {
  if (item?.type === 'seal') return sealDisplayText(item)
  return String(item?.content || '')
}

function normalizeTableRows(tableData) {
  if (!tableData) return []
  const rawRows = Array.isArray(tableData)
    ? tableData
    : Array.isArray(tableData.rows)
      ? tableData.rows
      : Array.isArray(tableData.data)
        ? tableData.data
        : []
  return rawRows.map((row) => {
    if (Array.isArray(row)) return row.map((cell) => String(cell?.text ?? cell?.content ?? cell ?? '').trim())
    if (row && typeof row === 'object') return Object.values(row).map((cell) => String(cell?.text ?? cell?.content ?? cell ?? '').trim())
    return [String(row ?? '').trim()]
  }).filter((row) => row.some(Boolean))
}

function tableColumnCount(block) {
  const rows = normalizeTableRows(block?.tableData)
  return Math.max(1, ...rows.map((row) => row.length))
}

function focusOcrBox(block, options = {}) {
  if (!block) return
  selectedOcrBoxId.value = block.id
  if (block.type === 'seal' && options.scroll !== false) {
    nextTick(() => sealCardRefs.get(block.id)?.scrollIntoView?.({ behavior: 'smooth', block: 'center' }))
  }
}

function setSealCardRef(block, el) {
  if (!block?.id) return
  if (el) sealCardRefs.set(block.id, el)
  else sealCardRefs.delete(block.id)
}

function sealImageDataUrl(block) {
  const raw = String(block?.raw?.seal_image_b64 || block?.seal_image_b64 || '').trim()
  if (!raw) return ''
  return raw.startsWith('data:') ? raw : `data:image/png;base64,${raw}`
}

function sealTextList(block) {
  const normalized = new Set()
  const addText = (value, bucket) => {
    const text = String(value || '').trim()
    if (!text) return
    const key = text.replace(/\s+/g, '')
    if (!key || normalized.has(key)) return
    normalized.add(key)
    bucket.push(text)
  }
  const parts = []
  if (block?.raw?.seal_api === 'baidu' || block?.seal_api === 'baidu') {
    addText(block?.raw?.seal_major || block?.seal_major || '', parts)
    const minor = block?.raw?.seal_minor || block?.seal_minor || []
    if (Array.isArray(minor)) minor.forEach((item) => addText(item, parts))
  }
  const rawItems = block?.raw?.texts || block?.raw?.lines || block?.lines || []
  normalizeOcrLines(rawItems).forEach((line) => addText(line.text, parts))
  String(block?.content || '').split(/\r?\n|\s{2,}/).forEach((item) => addText(item, parts))
  return parts
}

function sealPrimaryText(block) {
  const items = sealTextList(block)
  if (!items.length) return '未识别到印章文本'
  const score = (item, index) => {
    const text = String(item || '').trim()
    let value = 0
    if (/(有限|公司|集团|委员会|管理|医院|学校|银行|政府|办公室|中心)/.test(text)) value += 8
    if (/专用章|合同章|财务章|公章|法人/.test(text)) value += 7
    if (/编号|编码|NO\.?/i.test(text)) value -= 4
    if (/^\d{6,}$/.test(text)) value -= 6
    if (/\d{6,}/.test(text)) value -= 2
    if (text.length >= 6 && text.length <= 24) value += 2
    value -= index * 0.35
    return value
  }
  return [...items].sort((a, b) => score(b, items.indexOf(b)) - score(a, items.indexOf(a)))[0] || items[0]
}

function sealApiSource(block) {
  return (block?.raw?.seal_api || block?.seal_api) === 'baidu' ? '百度印章识别' : null
}

function sealPreviewSrc(block) {
  const rect = sealCropRect(block)
  if (rect) return sourceImageUrl.value || pageImageUrl.value || ''
  const dataUrl = sealImageDataUrl(block)
  if (dataUrl) return dataUrl
  return ''
}

function sealCropRect(block) {
  return bboxToPercentRect(effectiveBlockBbox(block), 0.16)
}

function sealCropFrameStyle(block) {
  if (!sealCropRect(block) && sealImageDataUrl(block)) {
    return { maxHeight: '220px' }
  }
  const rect = sealCropRect(block)
  return rect ? { aspectRatio: `${Math.max(rect.width, 1)} / ${Math.max(rect.height, 1)}`, maxHeight: '220px' } : {}
}

function sealCropStyle(block) {
  const rect = sealCropRect(block)
  if (!rect) return {}
  return {
    position: 'relative',
    width: `${10000 / rect.width}%`,
    height: `${10000 / rect.height}%`,
    left: `-${(rect.x * 100) / rect.width}%`,
    top: `-${(rect.y * 100) / rect.height}%`,
  }
}

function handlePageImageLoad(event) {
  pageImageNaturalSize.value = {
    width: Number(event?.target?.naturalWidth || 0),
    height: Number(event?.target?.naturalHeight || 0),
  }
  syncPreviewViewportMetrics()
}

function switchImageViewMode(mode) {
  imageViewMode.value = mode
  if (mode === 'source') selectedOcrBoxId.value = ''
}

function syncPreviewViewportMetrics() {
  const width = Number(previewViewportRef.value?.clientWidth || 0)
  const height = Number(previewViewportRef.value?.clientHeight || 0)
  previewViewportWidth.value = Math.max(0, width - 24)
  previewViewportHeight.value = Math.max(0, height - 76)
}

function goToPage(page) {
  const first = pageRange.value[0] || 1
  const last = pageRange.value[pageRange.value.length - 1] || first
  currentPage.value = Math.min(Math.max(Number(page) || first, first), last)
}

function changePreviewScale(delta) {
  previewScale.value = Math.min(1.6, Math.max(0.7, Number((previewScale.value + delta).toFixed(2))))
}

function resetPreviewScale() {
  previewScale.value = 1
}

async function copyTextValue(text, successText = '内容已复制') {
  if (!text) return
  try {
    if (navigator?.clipboard?.writeText) await navigator.clipboard.writeText(text)
    else {
      const textarea = document.createElement('textarea')
      textarea.value = text
      textarea.setAttribute('readonly', '')
      textarea.style.position = 'fixed'
      textarea.style.opacity = '0'
      document.body.appendChild(textarea)
      textarea.select()
      document.execCommand('copy')
      document.body.removeChild(textarea)
    }
    opMsg.value = { ok: true, text: successText }
  } catch (error) {
    opMsg.value = { ok: false, text: '复制失败，请手动选择文本' }
  }
}

async function copyCurrentPageJson() {
  await copyTextValue(currentPageJsonText.value, '当前页 JSON 已复制')
}

async function copyResultItem(item) {
  await copyTextValue(itemBodyText(item) || item?.content || '', '当前结构内容已复制')
}

async function copySealText(block) {
  const text = sealTextList(block).join('\n') || block?.content || ''
  await copyTextValue(text, '印章识别文本已复制')
}

function isEditingItem(item) {
  return editingTextKey.value && editingTextKey.value === correctionKeyForItem(item)
}

function startTextCorrection(item) {
  if (!isTextCorrectable(item)) return
  focusOcrBox(item, { scroll: false })
  editingTextKey.value = correctionKeyForItem(item)
  editingTextDraft.value = String(textCorrectionForItem(item)?.text || itemBodyText(item) || item?.content || '')
}

function cancelTextCorrection() {
  editingTextKey.value = ''
  editingTextDraft.value = ''
}

function saveTextCorrection(item) {
  if (!isTextCorrectable(item)) return
  const key = correctionKeyForItem(item)
  const docKey = getDocKey(selectedDoc.value)
  const pageNo = Number(_currentPageEntry.value?.page_no || currentPage.value || 1)
  const value = String(editingTextDraft.value || '').trim()
  const original = String(parsedResultItemsByKey.value.get(overlayTargetKey(item))?.content || item?.content || '').trim()
  if (!value) {
    opMsg.value = { ok: false, text: '纠正内容不能为空' }
    return
  }
  markStructureDirty()
  if (value === original) {
    const next = { ...textCorrections.value }
    delete next[key]
    textCorrections.value = next
    opMsg.value = { ok: true, text: '已恢复原始文本' }
  } else {
    textCorrections.value = {
      ...textCorrections.value,
      [key]: {
        key,
        doc_key: docKey,
        page_no: pageNo,
        item_key: overlayTargetKey(item),
        text: value,
        source_ids: Array.isArray(item?._sourceIds) ? [...item._sourceIds] : [],
      },
    }
    opMsg.value = { ok: true, text: '文本块纠正已保存（本地）' }
  }
  cancelTextCorrection()
}

function requestSealCorrection(block) {
  focusOcrBox(block, { scroll: false })
  opMsg.value = { ok: true, text: '已定位印章区域，可在后续纠正流程中核对文本' }
}

function docConfidence(doc) { return doc?.confidence ?? doc?.evidence?.confidence ?? null }
function confColor(c) { return c == null ? 'text-slate-400' : c >= 0.8 ? 'text-green-600' : c >= 0.5 ? 'text-amber-600' : 'text-red-600' }
function docSeqClass(doc) { return doc.risk_level === 'high' ? 'bg-red-100 text-red-700' : doc.risk_level === 'medium' ? 'bg-amber-100 text-amber-700' : 'bg-slate-100 text-slate-600' }
function riskTagClass(level) { return level === 'high' ? 'bg-red-100 text-red-700' : level === 'medium' ? 'bg-amber-100 text-amber-700' : 'bg-slate-100 text-slate-500' }
function isBoundaryPage(p) { return docs.value.some(d => Number(d.start_page) === p) }
function getDocKey(doc) { const key = doc?.id ?? doc?.doc_id; return key == null ? '' : String(key) }
function getDocSpan(doc) {
  const start = Number(doc?.start_page || 1)
  const end = Number(doc?.end_page || start)
  if (Number.isFinite(start) && Number.isFinite(end) && end >= start) return { start, end }
  const pageCount = Number(doc?.page_count || (Array.isArray(doc?.pages) ? doc.pages.length : doc?.pages) || 1)
  const count = Number.isFinite(pageCount) && pageCount > 0 ? pageCount : 1
  return { start, end: start + count - 1 }
}
function markStructureDirty() { hasLocalStructureChanges.value = true }

function confirmDoc(idx) {
  if (idx < 0 || idx >= docs.value.length) return
  markStructureDirty()
  docs.value[idx]._confirmed = true
  opMsg.value = { ok: true, text: `件 ${idx + 1} 已确认` }
  const next = docs.value.findIndex((d, i) => i > idx && !d._confirmed)
  if (next >= 0) setTimeout(() => selectDoc(next), 200)
}
function unconfirmDoc(idx) {
  if (idx >= 0 && idx < docs.value.length) {
    markStructureDirty()
    docs.value[idx]._confirmed = false
  }
}
function confirmAllSafe() {
  let count = 0
  docs.value.forEach(d => {
    if (!d._confirmed && (!d.risk_level || d.risk_level === 'none')) {
      const c = docConfidence(d); if (c == null || c >= 0.6) { d._confirmed = true; count++ }
    }
  })
  if (count > 0) markStructureDirty()
  opMsg.value = { ok: true, text: `已批量确认 ${count} 件` }
}

function extractArray(data, keys = ['items']) {
  for (const key of keys) {
    if (Array.isArray(data?.[key])) return data[key]
  }
  if (Array.isArray(data)) return data
  return []
}

async function loadTask(options = {}) {
  loadError.value = ''
  const previousDocKey = options.preserveSelection === false ? '' : getDocKey(selectedDoc.value)
  const previousPage = currentPage.value
  const isAutoRefresh = options.silent || false
  const previousImageViewMode = imageViewMode.value
  const previousPreviewScale = previewScale.value
  const previousSelectedOcrBoxId = selectedOcrBoxId.value
  try {
    const res = await getReviewTask(taskId)
    const newTask = res.data || null
    const taskDocs = newTask?.docs || newTask?.doc_units || []

    // For auto-refresh: skip full rebuild if status and doc structure unchanged
    if (isAutoRefresh && task.value && docs.value.length) {
      const oldStatus = task.value.status
      const newStatus = newTask?.status
      const oldDocKeys = docs.value.map(d => getDocKey(d)).join(',')
      const newDocKeys = (Array.isArray(taskDocs) ? taskDocs : []).map(d => getDocKey(d)).join(',')
      if (oldStatus === newStatus && oldDocKeys === newDocKeys) {
        // Only update task-level metadata, don't rebuild docs/selection/image
        task.value = newTask
        lastRefreshedAt.value = new Date()
        return
      }
    }

    task.value = newTask
    if (Array.isArray(taskDocs) && taskDocs.length) {
      docs.value = taskDocs.map(d => ({ ...d, _confirmed: false }))
    } else if (newTask?.batch_id) {
      const r = await listDocUnits(newTask.batch_id)
      docs.value = extractArray(r.data).map(d => ({ ...d, _confirmed: false }))
    } else { docs.value = [] }
    if (docs.value.length) {
      const nextIndex = previousDocKey
        ? docs.value.findIndex((doc) => getDocKey(doc) === previousDocKey)
        : 0
      const targetIndex = nextIndex >= 0 ? nextIndex : 0
      const preservePage = Boolean(previousDocKey) && targetIndex >= 0 && getDocKey(docs.value[targetIndex]) === previousDocKey
      const preserveViewState = isAutoRefresh && preservePage
      selectDoc(targetIndex, {
        preservePage,
        page: previousPage,
        preserveViewState,
        imageViewMode: previousImageViewMode,
        previewScale: previousPreviewScale,
        selectedOcrBoxId: previousSelectedOcrBoxId,
      })
    } else {
      selectedIdx.value = 0
      currentPage.value = 1
    }
    textCorrections.value = {}
    cancelTextCorrection()
    hasLocalStructureChanges.value = false
    lastRefreshedAt.value = new Date()
  } catch (error) { loadError.value = error?.response?.data?.detail || '加载审核任务失败，请返回重试。' }
}
function selectDoc(idx, options = {}) {
  selectedIdx.value = idx
  const doc = docs.value[idx]
  if (!doc) {
    currentPage.value = 1
    return
  }
  const span = getDocSpan(doc)
  const requestedPage = options.preservePage ? Number(options.page || span.start) : span.start
  const newPage = Math.min(Math.max(requestedPage, span.start), span.end)
  const pageChanged = newPage !== currentPage.value
  const preserveViewState = Boolean(options.preserveViewState)
  currentPage.value = newPage
  selectedOcrBoxId.value = preserveViewState ? String(options.selectedOcrBoxId || '') : ''
  imageViewMode.value = preserveViewState ? String(options.imageViewMode || imageViewMode.value || 'preview') : 'preview'
  previewScale.value = preserveViewState ? Number(options.previewScale || previewScale.value || 1) : 1
  sealCardRefs.clear()
  if (pageChanged || !preserveViewState) {
    pageImageNaturalSize.value = { width: 0, height: 0 }
  }
  cancelTextCorrection()
}

function onDragStart(idx, e) { dragFrom.value = idx; e.dataTransfer.effectAllowed = 'move' }
function onDrop(idx) {
  dragOverIdx.value = -1
  if (dragFrom.value < 0 || dragFrom.value === idx) return
  const list = [...docs.value]; const [moved] = list.splice(dragFrom.value, 1); list.splice(idx, 0, moved)
  markStructureDirty()
  docs.value = list; selectedIdx.value = idx; dragFrom.value = -1
  opMsg.value = { ok: true, text: '已调整顺序（本地）' }
}

function mergeWithPrev() {
  if (selectedIdx.value <= 0) return
  markStructureDirty()
  const prev = docs.value[selectedIdx.value - 1], cur = docs.value[selectedIdx.value]
  prev.end_page = cur.end_page || prev.end_page
  prev.page_count = (Number(prev.page_count) || 0) + (Number(cur.page_count) || 0)
  // Merge ocr_pages arrays
  if (Array.isArray(cur.ocr_pages) && cur.ocr_pages.length) {
    prev.ocr_pages = [...(prev.ocr_pages || []), ...cur.ocr_pages]
  }
  prev._confirmed = false; docs.value.splice(selectedIdx.value, 1)
  selectedIdx.value = Math.max(0, selectedIdx.value - 1)
  opMsg.value = { ok: true, text: '已合并到前件（本地）' }
}
function splitAsNew() {
  if (selectedIdx.value < 0) return
  markStructureDirty()
  const cur = docs.value[selectedIdx.value]
  const splitPage = currentPage.value
  const curStart = Number(cur.start_page || 1)

  // Split ocr_pages between current doc and new doc
  const allPages = Array.isArray(cur.ocr_pages) ? cur.ocr_pages : []
  const splitLocalIdx = Math.max(0, splitPage - curStart)
  const newDocPages = allPages.slice(splitLocalIdx)
  const curDocPages = allPages.slice(0, splitLocalIdx)

  const newDoc = {
    id: `new_${Date.now()}`,
    title: `拆分件（从第${splitPage}页）`,
    start_page: splitPage,
    end_page: cur.end_page,
    page_count: (Number(cur.end_page) || splitPage) - splitPage + 1,
    status: 'pending',
    risk_level: 'medium',
    _confirmed: false,
    ocr_pages: newDocPages,
    pdf_url: cur.pdf_url || null,
    preview_url: cur.preview_url || null,
  }
  cur.end_page = splitPage - 1
  cur.page_count = (Number(cur.end_page) || 0) - (Number(cur.start_page) || 0) + 1
  cur.ocr_pages = curDocPages
  cur._confirmed = false
  docs.value.splice(selectedIdx.value + 1, 0, newDoc); selectedIdx.value += 1
  opMsg.value = { ok: true, text: '已拆分为新件（本地）' }
}
function setAsNextFirst() {
  if (selectedIdx.value < 0 || selectedIdx.value >= docs.value.length - 1) return
  markStructureDirty()
  const cur = docs.value[selectedIdx.value], next = docs.value[selectedIdx.value + 1]
  const curStart = Number(cur.start_page || 1)
  const splitLocalIdx = Math.max(0, currentPage.value - curStart)
  // Move ocr_pages from split point onward to the next doc
  const curPages = Array.isArray(cur.ocr_pages) ? cur.ocr_pages : []
  const movedPages = curPages.slice(splitLocalIdx)
  cur.ocr_pages = curPages.slice(0, splitLocalIdx)
  next.ocr_pages = [...movedPages, ...(next.ocr_pages || [])]
  next.start_page = currentPage.value; cur.end_page = currentPage.value - 1
  cur.page_count = Math.max(0, (Number(cur.end_page) || 0) - (Number(cur.start_page) || 0) + 1)
  cur._confirmed = false; next._confirmed = false
  opMsg.value = { ok: true, text: '已设为后一件首页（本地）' }
}
function markEscalate() {
  if (selectedIdx.value < 0) return
  markStructureDirty()
  docs.value[selectedIdx.value].risk_level = 'high'; docs.value[selectedIdx.value].escalated = true; docs.value[selectedIdx.value]._confirmed = false
  opMsg.value = { ok: true, text: '已标记升级处理' }
}

function startAutoRefresh() {
  stopAutoRefresh()
  if (!autoRefreshEnabled.value) return
  structureRefreshTimer = window.setInterval(() => {
    if (!document.hidden && !showReworkModal.value && !submitting.value && !hasLocalStructureChanges.value) {
      loadTask({ silent: true })
    }
  }, AUTO_REFRESH_MS)
}

function stopAutoRefresh() {
  if (structureRefreshTimer) {
    window.clearInterval(structureRefreshTimer)
    structureRefreshTimer = null
  }
}

async function handleManualRefresh() {
  if (refreshing.value) return
  if (hasLocalStructureChanges.value) {
    opMsg.value = { ok: false, text: '存在未提交的边界调整，请先提交或撤销后再刷新' }
    return
  }
  refreshing.value = true
  try {
    await loadTask()
  } finally {
    refreshing.value = false
  }
}

async function submitStructure(decision, rejectPayload) {
  if (editingTextKey.value) {
    opMsg.value = { ok: false, text: '请先保存或取消当前文本纠正' }
    return
  }
  submitting.value = true; opMsg.value = null
  try {
    const payload = { decision, structure: docs.value.map((d, i) => ({ doc_id: d.id || d.doc_id, sequence: i, start_page: d.start_page, end_page: d.end_page, escalated: d.escalated || false })) }
    const corrections = Object.values(textCorrections.value)
    if (corrections.length) payload.metadata = { text_corrections: corrections }
    if (decision === 'reject' && rejectPayload) { payload.reason = rejectPayload.description; payload.rework = rejectPayload }
    await submitReview(taskId, payload); showReworkModal.value = false; router.push('/tasks')
  } catch (error) { opMsg.value = { ok: false, text: '提交失败：' + (error?.response?.data?.detail || error.message || '未知错误') } }
  finally { submitting.value = false }
}
function openReject() { showReworkModal.value = true }

function handleKeyboard(e) {
  const tag = e.target?.tagName?.toLowerCase()
  if (tag === 'input' || tag === 'textarea' || tag === 'select') return
  if (e.key === 'ArrowUp' && !e.ctrlKey) { e.preventDefault(); if (selectedIdx.value > 0) selectDoc(selectedIdx.value - 1) }
  else if (e.key === 'ArrowDown' && !e.ctrlKey) { e.preventDefault(); if (selectedIdx.value < docs.value.length - 1) selectDoc(selectedIdx.value + 1) }
  else if (e.key === ' ' && !e.shiftKey) { e.preventDefault(); if (!isTaskReadOnly.value && selectedDoc.value && !selectedDoc.value._confirmed) confirmDoc(selectedIdx.value) }
  else if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); if (!isTaskReadOnly.value && confirmedCount.value >= docs.value.length) submitStructure('approve') }
}

watch(autoRefreshEnabled, (active) => {
  if (active) {
    startAutoRefresh()
  } else {
    stopAutoRefresh()
  }
})

watch(selectedIdx, () => { pdfLoadFailed.value = false })
watch(currentPage, () => {
  selectedOcrBoxId.value = ''
  sealCardRefs.clear()
  pageImageNaturalSize.value = { width: 0, height: 0 }
  cancelTextCorrection()
  syncPreviewViewportMetrics()
})
watch(sourceImageUrl, (url) => {
  if (!url && imageViewMode.value === 'source') imageViewMode.value = 'preview'
})
watch(pageImageUrl, () => {
  syncPreviewViewportMetrics()
})

onMounted(() => {
  loadTask()
  document.addEventListener('keydown', handleKeyboard)
  window.addEventListener('resize', syncPreviewViewportMetrics)
  previewResizeObserver = typeof ResizeObserver !== 'undefined'
    ? new ResizeObserver(() => syncPreviewViewportMetrics())
    : null
  if (previewResizeObserver && previewViewportRef.value) {
    previewResizeObserver.observe(previewViewportRef.value)
  }
  nextTick(() => syncPreviewViewportMetrics())
})
onUnmounted(() => {
  stopAutoRefresh()
  document.removeEventListener('keydown', handleKeyboard)
  window.removeEventListener('resize', syncPreviewViewportMetrics)
  previewResizeObserver?.disconnect?.()
  previewResizeObserver = null
})
</script>
