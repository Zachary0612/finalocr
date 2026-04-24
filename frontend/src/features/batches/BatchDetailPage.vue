<template>
  <AppShell>
    <div class="flex flex-1 flex-col gap-5 px-6 py-5 animate-slide-up overflow-auto bg-[#f5f7fa]">

      <!-- ═══ Header card ═══ -->
      <section class="rounded-xl bg-white px-7 py-5 shadow-sm border border-slate-200/60">
        <div class="flex items-start justify-between">
          <div>
            <h1 class="text-xl font-bold text-slate-800 leading-tight">
              批次详情<span class="text-slate-400 font-normal"> - </span><span class="font-semibold">{{ batch.batch_id || batch.id || batchId }}</span>
            </h1>
            <p class="mt-1 text-sm text-slate-500">
              创建于 {{ fmt(batch.created_at) }}
              <template v-if="batch.created_by"> · 创建人 {{ batch.created_by }}</template>
              <template v-if="batch.policy_snapshot_version"> · 策略 {{ batch.policy_snapshot_version }}</template>
              <template v-if="isSysAdmin && (batch.tenant_name || batch.tenant_id)"> · 租户 {{ batch.tenant_name || batch.tenant_id }}</template>
            </p>
          </div>
          <div class="flex items-center gap-2 flex-shrink-0">
            <span v-if="refreshStatusText" class="text-xs text-slate-400 hidden md:inline">{{ refreshStatusText }}</span>
            <button @click="handleManualRefresh" :disabled="refreshing" class="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-500 transition hover:bg-slate-50 hover:shadow-sm disabled:opacity-50">
              <svg class="h-3.5 w-3.5" :class="{ 'animate-spin': refreshing }" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M16.023 9.348h4.992v-.001M2.985 19.644v-4.992m0 0h4.992m-4.993 0l3.181 3.183a8.25 8.25 0 0013.803-3.7M4.031 9.865a8.25 8.25 0 0113.803-3.7l3.181 3.182m0-4.991v4.99"/></svg>
              {{ refreshing ? '刷新中' : '刷新' }}
            </button>
            <button v-if="canStartWorkflow" @click="handleStartWorkflow" :disabled="starting" class="gov-btn px-4 py-1.5 text-xs">
              {{ starting ? '启动中...' : '处理批次' }}
            </button>
            <button v-if="canReview" @click="goTask" class="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-3 py-1.5 text-xs font-medium text-blue-700 transition hover:bg-blue-100">
              进入任务列表
            </button>
          </div>
        </div>

        <!-- Stepper progress -->
        <div class="mt-5 flex items-center overflow-x-auto pb-1 scrollbar-thin">
          <template v-for="(s, idx) in displayStages" :key="s.name || idx">
            <div class="flex flex-col items-center flex-shrink-0" :style="{ minWidth: displayStages.length > 6 ? '48px' : '64px' }">
              <div class="flex items-center justify-center rounded-full font-bold transition-all"
                :class="[stepCircleClass(s.status, idx), displayStages.length > 6 ? 'h-7 w-7 text-xs' : 'h-8 w-8 text-sm']">
                {{ idx + 1 }}
              </div>
              <span class="mt-1 whitespace-nowrap" :class="[s.status === 'done' || s.status === 'active' ? 'text-slate-700 font-medium' : 'text-slate-400', displayStages.length > 6 ? 'text-[10px]' : 'text-xs']">{{ s.label }}</span>
            </div>
            <div v-if="idx < displayStages.length - 1" class="flex-1 mx-0.5" style="min-width: 20px">
              <div class="h-0.5 rounded-full transition-all" :class="stepLineClass(s.status)"></div>
            </div>
          </template>
          <template v-if="!displayStages.length">
            <span class="text-sm text-slate-400">暂无进度信息</span>
          </template>
        </div>
      </section>

      <div v-if="opMsg" class="rounded-lg border px-4 py-2.5 text-sm" :class="opMsg.ok ? 'border-green-200 bg-green-50 text-green-700' : 'border-red-200 bg-red-50 text-red-700'">
        {{ opMsg.text }}
      </div>

      <!-- ═══ Two-column body ═══ -->
      <div class="grid flex-1 grid-cols-1 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] gap-5 overflow-hidden" style="min-height: 320px">

        <!-- ─── Left column: upload + file tree ─── -->
        <div class="flex flex-col gap-4 overflow-hidden">

          <!-- Upload card -->
          <section v-if="canUpload" class="rounded-xl bg-white border border-slate-200/60 shadow-sm overflow-hidden flex-shrink-0">
            <div
              class="flex flex-col items-center justify-center px-6 py-8 text-center transition-all"
              :class="isDragging ? 'bg-blue-50/60' : ''"
              @dragover.prevent="isDragging = true"
              @dragleave.prevent="isDragging = false"
              @drop.prevent="isDragging = false; handleDrop($event)"
            >
              <input type="file" multiple accept=".pdf,.jpg,.jpeg,.png,.tiff,.tif" class="hidden" ref="fileInputRef" @change="handleFileSelect" />
              <input type="file" webkitdirectory multiple class="hidden" ref="folderInputRef" @change="handleFolderSelect" />
              <div class="flex h-12 w-12 items-center justify-center rounded-full bg-blue-50 mb-3">
                <svg class="h-6 w-6 text-blue-500" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5m-13.5-9L12 3m0 0l4.5 4.5M12 3v13.5"/></svg>
              </div>
              <p class="text-sm font-semibold text-slate-700">拖拽文件或文件夹到此处</p>
              <p class="mt-1 text-xs text-slate-400">支持 PDF, JPG, PNG, TIFF (单文件最大 50MB)</p>
              <div class="mt-4 flex items-center gap-2">
                <button type="button" @click.stop="fileInputRef?.click()" class="rounded-lg border border-blue-500 bg-white px-4 py-1.5 text-sm font-medium text-blue-600 transition hover:bg-blue-50">
                  选择文件
                </button>
                <button type="button" @click.stop="folderInputRef?.click()" class="rounded-lg border border-slate-300 bg-white px-4 py-1.5 text-sm font-medium text-slate-600 transition hover:bg-slate-50">
                  选择文件夹
                </button>
              </div>
              <div v-if="uploading" class="mt-3 flex items-center gap-2 text-sm text-blue-600">
                <svg class="h-4 w-4 animate-spin" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path d="M4 12a8 8 0 018-8v4l3-3-3-3v4a8 8 0 100 16 8 8 0 008-8h-4"/></svg>
                正在上传...
              </div>
            </div>
          </section>

          <!-- Source file tree -->
          <section class="flex flex-col flex-1 rounded-xl bg-white border border-slate-200/60 shadow-sm overflow-hidden">
            <div class="flex items-center justify-between border-b border-slate-100 px-5 py-3">
              <div class="flex items-center gap-2.5">
                <svg class="h-5 w-5 text-blue-500" fill="currentColor" viewBox="0 0 20 20"><path d="M2 6a2 2 0 012-2h5l2 2h5a2 2 0 012 2v6a2 2 0 01-2 2H4a2 2 0 01-2-2V6z"/></svg>
                <h2 class="text-sm font-bold text-slate-800">源文件目录</h2>
              </div>
              <div class="flex items-center gap-3">
                <span class="text-xs text-slate-400">{{ files.length }}个文件</span>
                <button
                  @click="fileViewMode = fileViewMode === 'tree' ? 'flat' : 'tree'"
                  class="text-xs text-blue-500 hover:underline"
                >{{ fileViewMode === 'tree' ? '列表' : '目录树' }}</button>
              </div>
            </div>
            <div class="flex-1 overflow-auto">
              <div v-if="filesLoading" class="flex items-center justify-center py-12">
                <svg class="h-5 w-5 animate-spin text-slate-300 mr-2" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path d="M4 12a8 8 0 018-8v4l3-3-3-3v4a8 8 0 100 16 8 8 0 008-8h-4"/></svg>
                <span class="text-sm text-slate-400">加载中...</span>
              </div>
              <div v-else-if="!files.length" class="flex flex-col items-center justify-center py-16 text-center">
                <div class="flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-100 mb-3">
                  <svg class="h-7 w-7 text-slate-300" fill="none" stroke="currentColor" stroke-width="1.2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m2.25 0H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z"/></svg>
                </div>
                <p class="text-sm text-slate-400">暂无文件，请上传</p>
              </div>

              <!-- Tree view -->
              <div v-else-if="fileViewMode === 'tree'" class="px-3 py-2 text-[13px] select-none">
                <template v-for="node in fileTree" :key="node.path">
                  <div
                    class="flex items-center gap-1.5 rounded-lg px-2.5 py-1 cursor-pointer transition-colors hover:bg-slate-50"
                    :style="{ paddingLeft: (node.depth * 16 + 8) + 'px' }"
                    @click="node.isDir ? toggleTreeNode(node.path) : undefined"
                  >
                    <template v-if="node.isDir">
                      <svg class="h-3.5 w-3.5 flex-shrink-0 transition-transform text-slate-400" :class="expandedDirs.has(node.path) ? 'rotate-90' : ''" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M8.25 4.5l7.5 7.5-7.5 7.5"/></svg>
                      <svg class="h-4 w-4 flex-shrink-0 text-amber-500" fill="currentColor" viewBox="0 0 20 20"><path d="M2 6a2 2 0 012-2h5l2 2h5a2 2 0 012 2v6a2 2 0 01-2 2H4a2 2 0 01-2-2V6z"/></svg>
                      <span class="font-medium text-slate-700">{{ node.name }}</span>
                      <span class="ml-1 text-xs text-slate-400">{{ node.fileCount }}</span>
                      <span v-if="canUpload && node.depth === 0" class="ml-auto text-xs">
                        <button
                          @click.stop="handleDeleteDir(node.path)"
                          class="hover:underline"
                          :class="confirmingDeleteDir === node.path ? 'text-red-600 font-semibold' : 'text-slate-400 hover:text-red-500'"
                          :disabled="deletingDir === node.path"
                        >{{ deletingDir === node.path ? '删除中...' : confirmingDeleteDir === node.path ? `确认删除?` : '删除' }}</button>
                      </span>
                    </template>
                    <template v-else>
                      <svg class="h-3.5 w-3.5 flex-shrink-0 text-slate-300 ml-4" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m2.25 0H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z"/></svg>
                      <span class="truncate text-slate-600">{{ node.name }}</span>
                      <span class="ml-auto flex items-center gap-2 text-xs text-slate-400 whitespace-nowrap">
                        <span>{{ formatSize(node.file?.size || node.file?.file_size) }}</span>
                        <button
                          v-if="canUpload"
                          @click.stop="handleDeleteFile(node.file)"
                          class="hover:underline"
                          :class="confirmingDelete === (node.file?.file_id || node.file?.id) ? 'text-red-600 font-semibold' : 'text-slate-400 hover:text-red-500'"
                          :disabled="deleting === (node.file?.file_id || node.file?.id)"
                        >{{ deleting === (node.file?.file_id || node.file?.id) ? '...' : confirmingDelete === (node.file?.file_id || node.file?.id) ? '确认?' : '删除' }}</button>
                      </span>
                    </template>
                  </div>
                </template>
              </div>

              <!-- Flat table view -->
              <table v-else class="w-full text-[13px]">
                <thead>
                  <tr class="border-b border-slate-100 bg-slate-50/50">
                    <th class="px-4 py-2 text-left text-xs font-semibold text-slate-400">文件名</th>
                    <th class="px-4 py-2 text-left text-xs font-semibold text-slate-400">路径</th>
                    <th class="px-4 py-2 text-left text-xs font-semibold text-slate-400">大小</th>
                    <th v-if="canUpload" class="px-4 py-2 text-right text-xs font-semibold text-slate-400">操作</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100">
                  <tr v-for="f in files" :key="f.id || f.file_id || f.name" class="group hover:bg-slate-50/60">
                    <td class="px-4 py-1.5 text-slate-700">
                      <div class="flex items-center gap-1.5">
                        <svg class="h-3.5 w-3.5 flex-shrink-0 text-slate-300" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m2.25 0H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z" /></svg>
                        <span class="truncate max-w-[200px]">{{ f.name || f.file_name || f.original_name || '-' }}</span>
                      </div>
                    </td>
                    <td class="px-4 py-1.5 text-slate-400 font-mono text-xs">{{ f.archive_path || '-' }}</td>
                    <td class="px-4 py-1.5 text-slate-400">{{ formatSize(f.size || f.file_size) }}</td>
                    <td v-if="canUpload" class="px-4 py-1.5 text-right">
                      <button
                        @click="handleDeleteFile(f)"
                        class="text-xs hover:underline"
                        :class="[confirmingDelete === (f.file_id || f.id) ? 'visible text-red-600 font-semibold' : 'invisible text-slate-400 hover:text-red-500 group-hover:visible']"
                        :disabled="deleting === (f.file_id || f.id)"
                      >{{ deleting === (f.file_id || f.id) ? '...' : confirmingDelete === (f.file_id || f.id) ? '确认?' : '删除' }}</button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>
        </div>

        <!-- ─── Right column: results panel ─── -->
        <section class="flex flex-col rounded-xl bg-white border border-slate-200/60 shadow-sm overflow-hidden">
          <div class="flex items-center justify-between border-b border-slate-100 px-5 py-3">
            <div class="flex items-center gap-2.5">
              <svg class="h-5 w-5 text-blue-500" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3.75 6A2.25 2.25 0 016 3.75h2.25A2.25 2.25 0 0110.5 6v2.25a2.25 2.25 0 01-2.25 2.25H6a2.25 2.25 0 01-2.25-2.25V6zM3.75 15.75A2.25 2.25 0 016 13.5h2.25a2.25 2.25 0 012.25 2.25V18a2.25 2.25 0 01-2.25 2.25H6A2.25 2.25 0 013.75 18v-2.25zM13.5 6a2.25 2.25 0 012.25-2.25H18A2.25 2.25 0 0120.25 6v2.25A2.25 2.25 0 0118 10.5h-2.25a2.25 2.25 0 01-2.25-2.25V6zM13.5 15.75a2.25 2.25 0 012.25-2.25H18a2.25 2.25 0 012.25 2.25V18A2.25 2.25 0 0118 20.25h-2.25A2.25 2.25 0 0113.5 18v-2.25z"/></svg>
              <h2 class="text-sm font-bold text-slate-800">分拣结果</h2>
            </div>
            <div class="flex items-center gap-2">
              <button
                v-if="docUnits.length"
                @click="handleExportExcel"
                :disabled="exportingExcel"
                class="inline-flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700 transition hover:bg-emerald-100 disabled:opacity-50"
              >
                <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5M16.5 12L12 16.5m0 0L7.5 12m4.5 4.5V3"/></svg>
                {{ exportingExcel ? '导出中...' : '导出Excel' }}
              </button>
              <button
                v-if="docUnits.length"
                @click="handleExportTree"
                :disabled="exporting"
                class="inline-flex items-center gap-1.5 rounded-lg border border-green-200 bg-green-50 px-3 py-1 text-xs font-medium text-green-700 transition hover:bg-green-100 disabled:opacity-50"
              >
                <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5M16.5 12L12 16.5m0 0L7.5 12m4.5 4.5V3"/></svg>
                {{ exporting ? '导出中...' : '导出ZIP' }}
              </button>
              <div v-if="docUnits.length" class="relative">
                <button
                  @click="showPdfExportPopover = !showPdfExportPopover"
                  :disabled="exportingPdf"
                  class="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-medium text-blue-700 transition hover:bg-blue-100 disabled:opacity-50"
                >
                  <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5M16.5 12L12 16.5m0 0L7.5 12m4.5 4.5V3"/></svg>
                  {{ exportingPdf ? '生成中...' : '双层PDF' }}
                </button>
                <!-- Click-outside overlay -->
                <div v-if="showPdfExportPopover && !exportingPdf" class="fixed inset-0 z-20" @click="showPdfExportPopover = false"></div>
                <!-- Export options popover -->
                <div v-if="showPdfExportPopover && !exportingPdf"
                  class="absolute right-0 top-full mt-1.5 z-30 w-64 rounded-lg border border-slate-200 bg-white p-3 shadow-lg text-[12px]">
                  <p class="font-semibold text-slate-700 mb-2">导出双层可检索 PDF</p>
                  <label class="flex items-start gap-2 cursor-pointer select-none mb-3">
                    <input type="checkbox" v-model="pdfIncludeStamp"
                      class="mt-0.5 h-3.5 w-3.5 rounded border-slate-300 text-blue-600 focus:ring-blue-500" />
                    <span class="text-slate-600 leading-relaxed">
                      添加归档章首页
                      <span class="block text-[11px] text-slate-400">根据档号自动生成归档章并插入每个文档 PDF 开头</span>
                    </span>
                  </label>
                  <div class="flex items-center justify-end gap-2">
                    <button @click="showPdfExportPopover = false"
                      class="rounded-md border border-slate-200 px-3 py-1 text-slate-500 hover:bg-slate-50 transition">取消</button>
                    <button @click="handleExportSearchablePdf"
                      class="rounded-md bg-blue-600 px-3 py-1 text-white font-medium hover:bg-blue-700 transition">确认导出</button>
                  </div>
                </div>
              </div>
              <button
                v-if="docUnits.length"
                @click="showArchiveNaming = true"
                class="inline-flex items-center gap-1.5 rounded-lg border border-violet-200 bg-violet-50 px-3 py-1 text-xs font-medium text-violet-700 transition hover:bg-violet-100"
              >
                <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9.568 3H5.25A2.25 2.25 0 003 5.25v4.318c0 .597.237 1.17.659 1.591l9.581 9.581c.699.699 1.78.872 2.607.33a18.095 18.095 0 005.223-5.223c.542-.827.369-1.908-.33-2.607L11.16 3.66A2.25 2.25 0 009.568 3z"/><path stroke-linecap="round" stroke-linejoin="round" d="M6 6h.008v.008H6V6z"/></svg>
                档号命名
              </button>
              <button
                @click="docViewMode = docViewMode === 'tree' ? 'flat' : 'tree'"
                class="text-xs text-blue-500 hover:underline"
              >{{ docViewMode === 'tree' ? '查看原则' : '目录树' }}</button>
            </div>
          </div>
          <div class="flex-1 overflow-auto">
            <div v-if="docsLoading" class="flex items-center justify-center py-16">
              <svg class="h-5 w-5 animate-spin text-slate-300 mr-2" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path d="M4 12a8 8 0 018-8v4l3-3-3-3v4a8 8 0 100 16 8 8 0 008-8h-4"/></svg>
              <span class="text-sm text-slate-400">加载中...</span>
            </div>
            <div v-else-if="!docUnits.length" class="flex flex-col items-center justify-center h-full py-20 text-center">
              <div class="flex h-16 w-16 items-center justify-center rounded-2xl bg-slate-100 mb-4">
                <svg class="h-8 w-8 text-slate-300" fill="none" stroke="currentColor" stroke-width="1.2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09zM18.259 8.715L18 9.75l-.259-1.035a3.375 3.375 0 00-2.455-2.456L14.25 6l1.036-.259a3.375 3.375 0 002.455-2.456L18 2.25l.259 1.035a3.375 3.375 0 002.455 2.456L21.75 6l-1.036.259a3.375 3.375 0 00-2.455 2.456zM16.894 20.567L16.5 21.75l-.394-1.183a2.25 2.25 0 00-1.423-1.423L13.5 18.75l1.183-.394a2.25 2.25 0 001.423-1.423l.394-1.183.394 1.183a2.25 2.25 0 001.423 1.423l1.183.394-1.183.394a2.25 2.25 0 00-1.423 1.423z"/></svg>
              </div>
              <p class="text-base font-semibold text-slate-500">等待处理</p>
              <p class="mt-1 text-sm text-slate-400">工作流执行后自动生成分类结果与元数据提取</p>
            </div>

            <!-- Doc tree view -->
            <div v-else-if="docViewMode === 'tree'" class="px-3 py-2 text-[13px] select-none">
              <template v-for="node in docTree" :key="node.path">
                <div
                  class="flex items-center gap-1.5 rounded-lg px-2.5 py-1 transition-colors hover:bg-slate-50"
                  :style="{ paddingLeft: (node.depth * 16 + 8) + 'px' }"
                  :class="node.isDir ? 'cursor-pointer' : ''"
                  @click="node.isDir ? toggleDocTreeNode(node.path) : undefined"
                >
                  <template v-if="node.isDir">
                    <svg class="h-3.5 w-3.5 flex-shrink-0 transition-transform text-slate-400" :class="expandedDocDirs.has(node.path) ? 'rotate-90' : ''" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M8.25 4.5l7.5 7.5-7.5 7.5"/></svg>
                    <svg class="h-4 w-4 flex-shrink-0 text-blue-500" fill="currentColor" viewBox="0 0 20 20"><path d="M2 6a2 2 0 012-2h5l2 2h5a2 2 0 012 2v6a2 2 0 01-2 2H4a2 2 0 01-2-2V6z"/></svg>
                    <span class="font-medium text-slate-700">{{ node.name }}</span>
                    <span class="ml-1 text-xs text-slate-400">{{ node.docCount }}</span>
                  </template>
                  <template v-else>
                    <svg class="h-3.5 w-3.5 flex-shrink-0 text-slate-300 ml-4" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m2.25 0H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z"/></svg>
                    <span class="truncate text-slate-600" :title="node.doc?.title || ''">{{ node.name }}</span>
                    <span class="ml-auto flex items-center gap-2 text-xs text-slate-400 whitespace-nowrap">
                      <span>p{{ node.doc?.start_page ?? '?' }}–{{ node.doc?.end_page ?? '?' }}</span>
                      <span v-if="node.doc?.confidence != null" class="rounded px-1 py-0.5 border text-[10px]" :class="confidenceClass(node.doc.confidence)">{{ (node.doc.confidence * 100).toFixed(0) }}%</span>
                      <StatusBadge :status="node.doc?.status" />
                    </span>
                  </template>
                </div>
              </template>
            </div>

            <!-- Doc flat table view -->
            <table v-else class="w-full text-[13px]">
              <thead>
                <tr class="border-b border-slate-100 bg-slate-50/50">
                  <th class="px-4 py-2 text-left text-xs font-semibold text-slate-400">档号</th>
                  <th class="px-4 py-2 text-left text-xs font-semibold text-slate-400">题名</th>
                  <th class="px-4 py-2 text-left text-xs font-semibold text-slate-400">页范围</th>
                  <th class="px-4 py-2 text-left text-xs font-semibold text-slate-400">置信度</th>
                  <th class="px-4 py-2 text-left text-xs font-semibold text-slate-400">状态</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                <tr v-for="d in docUnits" :key="d.doc_id || d.id" class="hover:bg-slate-50/60">
                  <td class="px-4 py-1.5 font-mono text-xs text-slate-700">{{ docArchiveNo(d) || '-' }}</td>
                  <td class="px-4 py-1.5 text-slate-700">{{ d.title || d.metadata?.title || '-' }}</td>
                  <td class="px-4 py-1.5 text-slate-400">{{ d.start_page ?? '-' }} – {{ d.end_page ?? '-' }}</td>
                  <td class="px-4 py-1.5">
                    <span v-if="d.confidence != null" class="text-xs rounded px-1.5 py-0.5 border" :class="confidenceClass(d.confidence)">{{ (d.confidence * 100).toFixed(0) }}%</span>
                    <span v-else class="text-slate-400">-</span>
                  </td>
                  <td class="px-4 py-1.5"><StatusBadge :status="d.status" /></td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>

    <!-- Archive naming modal — Teleported to body -->
    <Teleport to="body">
      <ArchiveNamingModal
        v-model="showArchiveNaming"
        :batch-id="batchId"
        @applied="onArchiveNamingApplied"
      />
    </Teleport>
  </AppShell>
</template>

<script setup>
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { formatDateTime } from '@/utils/datetime'

import AppShell from '@/layouts/AppShell.vue'
import StatusBadge from '@/shared/components/StatusBadge.vue'
import ArchiveNamingModal from '@/shared/components/ArchiveNamingModal.vue'
import { useAuthState } from '@/composables/useAuthState'
import {
  formatRefreshTime,
  getBatchProgressPercent,
  getBatchProgressSummary,
  isBatchAutoRefreshable,
} from '@/features/batches/progress'
import { getBatch, startBatchWorkflow, listBatchFiles, uploadBatchFiles, deleteBatchFile, listDocUnits, exportBatchTreeZip, exportBatchExcel, exportBatchSearchablePdf } from '@/api/archive'

const route = useRoute()
const router = useRouter()
const { authProfile } = useAuthState()

const batchId = route.params.id
const batch = ref({})
const isSysAdmin = computed(() => authProfile.value.isSysAdmin)
const stages = ref([])
const files = ref([])
const docUnits = ref([])
const filesLoading = ref(false)
const docsLoading = ref(false)
const uploading = ref(false)
const isDragging = ref(false)
const deleting = ref(null)
const fileInputRef = ref(null)
const folderInputRef = ref(null)
const fileViewMode = ref('tree')
const expandedDirs = ref(new Set())
const showArchiveNaming = ref(false)
const archiveNamingAutoShown = ref(false)
const showPdfExportPopover = ref(false)
const pdfIncludeStamp = ref(true)

function toggleTreeNode(path) {
  const s = expandedDirs.value
  if (s.has(path)) { s.delete(path) } else { s.add(path) }
  expandedDirs.value = new Set(s)
}

const fileTree = computed(() => {
  if (!files.value.length) return []

  const root = { children: new Map(), files: [] }

  for (const f of files.value) {
    const rawName = f.name || f.file_name || f.original_filename || f.original_name || 'unknown'
    const normalized = rawName.replace(/\\/g, '/')
    const parts = normalized.split('/').filter(Boolean)
    const dirSegments = parts.length > 1 ? parts.slice(0, -1) : []

    if (!dirSegments.length) {
      root.files.push(f)
      continue
    }

    let current = root
    for (const seg of dirSegments) {
      if (!current.children.has(seg)) {
        current.children.set(seg, { children: new Map(), files: [] })
      }
      current = current.children.get(seg)
    }
    current.files.push(f)
  }

  function countFiles(node) {
    let count = node.files.length
    for (const child of node.children.values()) count += countFiles(child)
    return count
  }

  const result = []
  const expanded = expandedDirs.value

  function walk(node, depth, pathPrefix) {
    const sortedDirs = [...node.children.entries()].sort((a, b) => a[0].localeCompare(b[0]))
    for (const [name, child] of sortedDirs) {
      const fullPath = pathPrefix ? `${pathPrefix}/${name}` : name
      const fc = countFiles(child)
      result.push({ path: fullPath, name, depth, isDir: true, fileCount: fc })
      if (expanded.has(fullPath)) {
        walk(child, depth + 1, fullPath)
      }
    }
    for (const f of node.files) {
      const fullName = f.name || f.file_name || f.original_filename || f.original_name || 'unknown'
      const basename = fullName.replace(/\\/g, '/').split('/').pop() || fullName
      result.push({ path: `${pathPrefix}/__file__${basename}`, name: basename, depth, isDir: false, file: f })
    }
  }

  walk(root, 0, '')

  if (result.length === 0) {
    for (const f of root.files) {
      const fname = f.name || f.file_name || f.original_name || 'unknown'
      result.push({ path: `__root__${fname}`, name: fname, depth: 0, isDir: false, file: f })
    }
  }

  return result
})
const docViewMode = ref('tree')
const expandedDocDirs = ref(new Set())

function toggleDocTreeNode(path) {
  const s = expandedDocDirs.value
  if (s.has(path)) { s.delete(path) } else { s.add(path) }
  expandedDocDirs.value = new Set(s)
}

function docArchiveNo(d) {
  const v = d.archive_no || d.metadata?.archive_no || d.metadata_json?.archive_no || ''
  if (v.startsWith('batch_') || v.startsWith('tmp_') || v.startsWith('doc_')) return ''
  return v
}

function docStoragePath(d) {
  const sp = d.storage_path || d.metadata?.storage_path || d.metadata_json?.storage_path
    || d.fields?.storage_path || ''
  if (sp) return sp
  const archNo = docArchiveNo(d)
  if (archNo && /^[A-Za-z]{1,6}[-·]/.test(archNo) && /\d{4}/.test(archNo)) {
    return archNo.replace(/[-·]+/g, '/')
  }
  return ''
}

const docTree = computed(() => {
  if (!docUnits.value.length) return []

  const root = { children: new Map(), docs: [] }

  for (const d of docUnits.value) {
    const sp = docStoragePath(d).replace(/^\/+/, '')
    const segments = sp.split('/').filter(Boolean)

    if (!segments.length) {
      if (!root.children.has('未分类')) {
        root.children.set('未分类', { children: new Map(), docs: [] })
      }
      root.children.get('未分类').docs.push(d)
      continue
    }

    let current = root
    for (const seg of segments) {
      if (!current.children.has(seg)) {
        current.children.set(seg, { children: new Map(), docs: [] })
      }
      current = current.children.get(seg)
    }
    current.docs.push(d)
  }

  function countDocs(node) {
    let count = node.docs.length
    for (const child of node.children.values()) count += countDocs(child)
    return count
  }

  const result = []
  const expanded = expandedDocDirs.value

  function walk(node, depth, pathPrefix) {
    const sortedDirs = [...node.children.entries()].sort((a, b) => a[0].localeCompare(b[0]))
    for (const [name, child] of sortedDirs) {
      const fullPath = pathPrefix ? `${pathPrefix}/${name}` : name
      const dc = countDocs(child)
      result.push({ path: fullPath, name, depth, isDir: true, docCount: dc })
      if (expanded.has(fullPath)) {
        walk(child, depth + 1, fullPath)
      }
    }
    for (const d of node.docs) {
      const rawTitle = d.title || d.metadata?.title || ''
      const isGenericTitle = /^文档\s*\d+$/.test(rawTitle)
      const label = (!isGenericTitle && rawTitle) || d.filename || docArchiveNo(d) || rawTitle || d.doc_id || d.id || '未命名'
      result.push({ path: `${pathPrefix}/__doc__${d.doc_id || d.id}`, name: label, depth, isDir: false, doc: d })
    }
  }

  walk(root, 0, '')

  if (result.length === 0) {
    for (const d of root.docs) {
      const rawTitle = d.title || d.metadata?.title || ''
      const isGenericTitle = /^文档\s*\d+$/.test(rawTitle)
      const label = (!isGenericTitle && rawTitle) || d.filename || docArchiveNo(d) || rawTitle || d.doc_id || d.id || '未命名'
      result.push({ path: `__root__${d.doc_id || d.id}`, name: label, depth: 0, isDir: false, doc: d })
    }
  }

  return result
})

function autoExpandDocTree() {
  const paths = new Set()
  for (const d of docUnits.value) {
    const sp = docStoragePath(d).replace(/^\/+/, '')
    const segs = sp.split('/').filter(Boolean)
    if (!segs.length) {
      paths.add('未分类')
      continue
    }
    let p = ''
    for (let i = 0; i < Math.min(segs.length, 3); i++) {
      p = p ? `${p}/${segs[i]}` : segs[i]
      paths.add(p)
    }
  }
  expandedDocDirs.value = paths
}

const exporting = ref(false)

async function handleExportTree() {
  exporting.value = true
  opMsg.value = null
  try {
    const res = await exportBatchTreeZip(batchId)
    const blob = new Blob([res.data], { type: 'application/zip' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `batch_${batchId}_archive.zip`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
    opMsg.value = { ok: true, text: '五级目录 ZIP 已导出' }
  } catch (e) {
    opMsg.value = { ok: false, text: '导出失败：' + (e?.response?.data?.detail || e.message || '未知错误') }
  } finally {
    exporting.value = false
  }
}

const exportingExcel = ref(false)

async function handleExportExcel() {
  exportingExcel.value = true
  opMsg.value = null
  try {
    const res = await exportBatchExcel(batchId)
    const blob = new Blob([res.data], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `batch_${batchId}_归档文件目录.xlsx`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
    opMsg.value = { ok: true, text: '归档文件目录 Excel 已导出' }
  } catch (e) {
    opMsg.value = { ok: false, text: '导出Excel失败：' + (e?.response?.data?.detail || e.message || '未知错误') }
  } finally {
    exportingExcel.value = false
  }
}

const exportingPdf = ref(false)

async function handleExportSearchablePdf() {
  showPdfExportPopover.value = false
  exportingPdf.value = true
  opMsg.value = null
  try {
    const res = await exportBatchSearchablePdf(batchId, { includeStamp: pdfIncludeStamp.value })
    const contentType = res.headers?.['content-type'] || ''
    const isZip = contentType.includes('zip')
    const blob = new Blob([res.data], { type: contentType || (isZip ? 'application/zip' : 'application/pdf') })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    // 从 content-disposition 提取文件名，回退到默认名
    const disposition = res.headers?.['content-disposition'] || ''
    const nameMatch = disposition.match(/filename\*?=(?:UTF-8''|"?)([^";]+)/i)
    a.download = nameMatch ? decodeURIComponent(nameMatch[1]) : (isZip ? `batch_${batchId}_searchable_pdfs.zip` : `batch_${batchId}_searchable.pdf`)
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
    opMsg.value = { ok: true, text: isZip ? '双层可检索 PDF（ZIP）已导出' : '双层可检索 PDF 已导出' }
  } catch (e) {
    opMsg.value = { ok: false, text: '导出双层PDF失败：' + (e?.response?.data?.detail || e.message || '未知错误') }
  } finally {
    exportingPdf.value = false
  }
}

function onArchiveNamingApplied(result) {
  opMsg.value = {
    ok: true,
    text: result.mode === 'existing'
      ? '档号已确认，目录树已生成'
      : `已为 ${result.applied || 0} 个文档分配档号` + (result.skipped ? `，${result.skipped} 个已跳过` : ''),
  }
  loadDocUnits()
}

const starting = ref(false)
const refreshing = ref(false)
const opMsg = ref(null)
const lastRefreshedAt = ref(null)

const AUTO_REFRESH_MS = 3000
let detailAutoRefreshTimer = null

const canReview = computed(() => authProfile.value.hasOperator)
const canUpload = computed(() => {
  if (isSysAdmin.value) return false
  const s = batch.value.status
  return !s || s === 'created' || s === 'pending' || s === 'draft'
})
const canStartWorkflow = computed(() => {
  if (isSysAdmin.value) return false
  const s = batch.value.status
  const availableInputs = Math.max(Number(batch.value.file_count || 0), Number(files.value.length || 0))
  return canReview.value && (s === 'created' || s === 'pending' || s === 'draft') && availableInputs > 0
})
const progressPercent = computed(() => getBatchProgressPercent(batch.value))
const progressSummary = computed(() => getBatchProgressSummary(batch.value))
const autoRefreshEnabled = computed(() => isBatchAutoRefreshable(batch.value))
const refreshStatusText = computed(() => {
  const stamp = formatRefreshTime(lastRefreshedAt.value)
  if (autoRefreshEnabled.value) {
    return stamp ? `${stamp} 更新 · 处理中自动刷新` : '处理中自动刷新'
  }
  return stamp ? `${stamp} 更新` : ''
})

function fmt(v) {
  return formatDateTime(v)
}

function formatSize(bytes) {
  if (!bytes) return '-'
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
}

function dotClass(status) {
  if (status === 'done') return 'bg-green-500'
  if (status === 'processing') return 'bg-blue-500 animate-pulse'
  if (status === 'failed') return 'bg-red-500'
  return 'bg-slate-300'
}

const DEFAULT_STAGES = [
  { name: 'created', label: '批次建立', status: 'pending' },
  { name: 'ocr', label: '智能处理', status: 'pending' },
  { name: 'review', label: '人工审核', status: 'pending' },
  { name: 'archive', label: '正式归档', status: 'pending' },
  { name: 'export', label: '导出归档', status: 'pending' },
]

const displayStages = computed(() => {
  try {
    const raw = Array.isArray(stages.value) ? stages.value : []
    if (raw.length) {
      return raw.map((s, i) => {
        if (typeof s === 'string') return { name: s, label: s, status: 'pending' }
        return { name: s.name || `stage_${i}`, label: s.label || s.name || `阶段${i + 1}`, status: s.status || 'pending' }
      })
    }
    const batchStatus = (batch.value?.status || '').toLowerCase()
    const statusMap = { created: 0, draft: 0, pending: 0, processing: 1, review: 2, archived: 3, done: 4, completed: 4 }
    const activeIdx = statusMap[batchStatus] ?? -1
    return DEFAULT_STAGES.map((s, i) => ({
      ...s,
      status: i < activeIdx ? 'done' : i === activeIdx ? 'active' : 'pending',
    }))
  } catch { return DEFAULT_STAGES }
})

function stepCircleClass(status, idx) {
  if (status === 'done') return 'bg-blue-600 text-white'
  if (status === 'active' || status === 'processing') return 'bg-blue-600 text-white ring-4 ring-blue-100'
  if (status === 'failed') return 'bg-red-500 text-white'
  return 'bg-slate-200 text-slate-500'
}

function stepLineClass(status) {
  if (status === 'done') return 'bg-blue-500'
  if (status === 'active' || status === 'processing') return 'bg-blue-300'
  return 'bg-slate-200'
}

function confidenceClass(c) {
  if (c >= 0.8) return 'border-green-300 text-green-700 bg-green-50'
  if (c >= 0.5) return 'border-amber-300 text-amber-700 bg-amber-50'
  return 'border-red-300 text-red-600 bg-red-50'
}

function goTask() {
  router.push({ path: '/tasks', query: { batchId } })
}

function extractArray(data, keys = ['items']) {
  for (const key of keys) {
    if (Array.isArray(data?.[key])) return data[key]
  }
  if (Array.isArray(data)) return data
  return []
}

async function load() {
  try {
    const res = await getBatch(batchId)
    batch.value = res.data || {}
    stages.value = batch.value.workflow_stages || []
  } catch (e) {
    console.error('加载批次详情失败', e)
  }
}

async function loadFiles() {
  filesLoading.value = true
  try {
    const res = await listBatchFiles(batchId)
    files.value = extractArray(res.data)
    autoExpandTree()
  } catch {
    files.value = []
  } finally {
    filesLoading.value = false
  }
}

function fileOriginalDirPath(f) {
  const rawName = f.name || f.file_name || f.original_filename || f.original_name || ''
  const parts = rawName.replace(/\\/g, '/').split('/').filter(Boolean)
  return parts.length > 1 ? parts.slice(0, -1).join('/') : ''
}

function autoExpandTree() {
  const paths = new Set()
  for (const f of files.value) {
    const segs = fileOriginalDirPath(f).split('/').filter(Boolean)
    let p = ''
    for (let i = 0; i < Math.min(segs.length, 3); i++) {
      p = p ? `${p}/${segs[i]}` : segs[i]
      paths.add(p)
    }
  }
  expandedDirs.value = paths
}

async function loadDocUnits(options = {}) {
  if (!options.silent) {
    docsLoading.value = true
  }
  try {
    const res = await listDocUnits(batchId)
    docUnits.value = extractArray(res.data)
    autoExpandDocTree()
    // Auto-show archive naming modal if docs exist but some lack archive numbers (once)
    if (!archiveNamingAutoShown.value && docUnits.value.length > 0) {
      const hasUnnamed = docUnits.value.some(d => !docArchiveNo(d))
      if (hasUnnamed) {
        archiveNamingAutoShown.value = true
        showArchiveNaming.value = true
      }
    }
  } catch {
    docUnits.value = []
  } finally {
    if (!options.silent) {
      docsLoading.value = false
    }
  }
}

function startAutoRefresh() {
  stopAutoRefresh()
  if (!autoRefreshEnabled.value) return
  detailAutoRefreshTimer = window.setInterval(() => {
    if (!document.hidden) {
      refreshAll({ silent: true })
    }
  }, AUTO_REFRESH_MS)
}

function stopAutoRefresh() {
  if (detailAutoRefreshTimer) {
    window.clearInterval(detailAutoRefreshTimer)
    detailAutoRefreshTimer = null
  }
}

async function refreshAll(options = {}) {
  if (refreshing.value) return
  refreshing.value = true
  try {
    await Promise.all([
      load().catch(err => {
        if (!options.silent) console.error('[BatchDetail] load failed', err)
      }),
      loadDocUnits(options).catch(err => {
        if (!options.silent) console.error('[BatchDetail] loadDocUnits failed', err)
      }),
      options.includeFiles ? loadFiles().catch(err => {
        if (!options.silent) console.error('[BatchDetail] loadFiles failed', err)
      }) : Promise.resolve(),
    ])
    lastRefreshedAt.value = new Date()
  } finally {
    refreshing.value = false
  }
}

async function handleManualRefresh() {
  await refreshAll({ includeFiles: true })
}

const ACCEPTED_EXTS = new Set(['.pdf', '.jpg', '.jpeg', '.png', '.tiff', '.tif'])

function isAcceptedFile(name) {
  const ext = '.' + (name || '').split('.').pop().toLowerCase()
  return ACCEPTED_EXTS.has(ext)
}

async function handleFileSelect(e) {
  const selected = e.target.files
  if (!selected?.length) return
  await doUpload(selected)
  e.target.value = ''
}

async function handleFolderSelect(e) {
  const all = Array.from(e.target.files || [])
  const accepted = all.filter(f => isAcceptedFile(f.name))
  if (!accepted.length) {
    opMsg.value = { ok: false, text: '所选文件夹中未找到支持的文件格式（PDF/JPG/PNG/TIFF）' }
  } else {
    await doUpload(accepted)
  }
  e.target.value = ''
}

async function handleDrop(e) {
  const items = e.dataTransfer?.items
  if (!items?.length) {
    const dropped = e.dataTransfer?.files
    if (dropped?.length) return doUpload(dropped)
    return
  }
  const files = []
  const pending = []
  for (const item of items) {
    if (item.kind !== 'file') continue
    const entry = item.webkitGetAsEntry?.()
    if (entry?.isDirectory) {
      pending.push(readDirEntry(entry, files))
    } else {
      const file = item.getAsFile()
      if (file && isAcceptedFile(file.name)) files.push(file)
    }
  }
  if (pending.length) await Promise.all(pending)
  if (!files.length) {
    opMsg.value = { ok: false, text: '未找到支持的文件格式（PDF/JPG/PNG/TIFF）' }
    return
  }
  await doUpload(files)
}

function readDirEntry(dirEntry, result) {
  return new Promise((resolve) => {
    const reader = dirEntry.createReader()
    const readBatch = () => {
      reader.readEntries(async (entries) => {
        if (!entries.length) { resolve(); return }
        const subs = []
        for (const entry of entries) {
          if (entry.isDirectory) {
            subs.push(readDirEntry(entry, result))
          } else {
            subs.push(new Promise((res) => {
              entry.file((f) => { if (isAcceptedFile(f.name)) result.push(f); res() }, res)
            }))
          }
        }
        await Promise.all(subs)
        readBatch()
      }, resolve)
    }
    readBatch()
  })
}

async function doUpload(fileList) {
  uploading.value = true
  opMsg.value = null
  try {
    const fd = new FormData()
    for (const f of fileList) fd.append('files', f)
    await uploadBatchFiles(batchId, fd)
    opMsg.value = { ok: true, text: `成功上传 ${fileList.length} 个文件` }
    await loadFiles()
  } catch (e) {
    opMsg.value = { ok: false, text: '上传失败：' + (e?.response?.data?.detail || e.message || '未知错误') }
  } finally {
    uploading.value = false
  }
}

const confirmingDelete = ref(null)
let confirmDeleteTimer = null

async function handleDeleteFile(file) {
  const fileId = file.file_id || file.id
  if (!fileId) return
  if (confirmingDelete.value !== fileId) {
    confirmingDelete.value = fileId
    clearTimeout(confirmDeleteTimer)
    confirmDeleteTimer = setTimeout(() => { confirmingDelete.value = null }, 3000)
    return
  }
  confirmingDelete.value = null
  clearTimeout(confirmDeleteTimer)
  const name = file.name || file.file_name || file.original_name || fileId
  deleting.value = fileId
  opMsg.value = null
  try {
    await deleteBatchFile(batchId, fileId)
    opMsg.value = { ok: true, text: `已删除文件「${name}」` }
    await loadFiles()
  } catch (e) {
    opMsg.value = { ok: false, text: '删除失败：' + (e?.response?.data?.detail || e.message || '未知错误') }
  } finally {
    deleting.value = null
  }
}

const confirmingDeleteDir = ref(null)
const deletingDir = ref(null)
let confirmDeleteDirTimer = null

function getFilesUnderPath(dirPath) {
  return files.value.filter(f => {
    const fp = fileOriginalDirPath(f)
    return fp === dirPath || fp.startsWith(dirPath + '/')
  })
}

async function handleDeleteDir(dirPath) {
  if (confirmingDeleteDir.value !== dirPath) {
    confirmingDeleteDir.value = dirPath
    clearTimeout(confirmDeleteDirTimer)
    confirmDeleteDirTimer = setTimeout(() => { confirmingDeleteDir.value = null }, 4000)
    return
  }
  confirmingDeleteDir.value = null
  clearTimeout(confirmDeleteDirTimer)
  const dirFiles = getFilesUnderPath(dirPath)
  if (!dirFiles.length) return
  deletingDir.value = dirPath
  opMsg.value = null
  let deleted = 0
  let lastErr = null
  for (const f of dirFiles) {
    const fid = f.file_id || f.id
    if (!fid) continue
    try {
      await deleteBatchFile(batchId, fid)
      deleted++
    } catch (e) {
      lastErr = e
    }
  }
  deletingDir.value = null
  if (lastErr && deleted === 0) {
    opMsg.value = { ok: false, text: '删除失败：' + (lastErr?.response?.data?.detail || lastErr.message || '未知错误') }
  } else {
    opMsg.value = { ok: true, text: `已删除目录「${dirPath}」下 ${deleted} 个文件` }
  }
  await loadFiles()
}

async function handleStartWorkflow() {
  starting.value = true
  opMsg.value = null
  try {
    await startBatchWorkflow(batchId, batch.value.policy_snapshot_id)
    opMsg.value = { ok: true, text: '工作流已启动' }
    await refreshAll()
  } catch (e) {
    opMsg.value = { ok: false, text: '启动失败：' + (e?.response?.data?.detail || e.message || '未知错误') }
  } finally {
    starting.value = false
  }
}

watch(autoRefreshEnabled, (enabled) => {
  if (enabled) {
    startAutoRefresh()
  } else {
    stopAutoRefresh()
  }
})

onMounted(async () => {
  await refreshAll({ includeFiles: true })
})

onBeforeUnmount(() => {
  stopAutoRefresh()
})
</script>
