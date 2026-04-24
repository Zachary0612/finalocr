<template>
  <div class="relative flex h-full flex-col">
    <!-- Continuous scroll area -->
    <div ref="container" class="flex-1 overflow-auto bg-[#e8e8e8]">
      <div class="flex flex-col items-center py-4 gap-3">
        <div
          v-for="n in numPages"
          :key="n"
          class="pdf-page-wrapper relative shadow-md bg-white"
          :ref="(el) => { if (el) pageWrappers[n - 1] = el }"
        >
          <canvas :ref="(el) => { if (el) canvasRefs[n - 1] = el }" />
          <div
            class="textLayer"
            :ref="(el) => { if (el) textLayerRefs[n - 1] = el }"
          />
        </div>
      </div>
    </div>

    <!-- Loading overlay -->
    <div v-if="loading" class="absolute inset-0 flex items-center justify-center bg-white/80 z-10">
      <svg class="h-8 w-8 animate-spin text-[var(--gov-primary)]" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
        <path d="M4 12a8 8 0 018-8v4l3-3-3-3v4a8 8 0 100 16 8 8 0 008-8h-4" />
      </svg>
    </div>

    <div v-if="loadErrorMsg && !loading" class="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-[#e8e8e8] z-10">
      <div class="rounded-xl bg-slate-200/80 p-5">
        <svg class="h-12 w-12 text-slate-400" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" d="M3.98 8.223A10.477 10.477 0 001.934 12c1.292 4.338 5.31 7.5 10.066 7.5.993 0 1.953-.138 2.863-.395M6.228 6.228A10.45 10.45 0 0112 4.5c4.756 0 8.773 3.162 10.065 7.498a10.523 10.523 0 01-4.293 5.774M6.228 6.228L3 3m3.228 3.228l3.65 3.65m7.894 7.894L21 21m-3.228-3.228l-3.65-3.65m0 0a3 3 0 10-4.243-4.243m4.242 4.242L9.88 9.88" />
        </svg>
      </div>
      <p class="text-sm font-medium text-slate-600">暂无预览</p>
      <p class="text-xs text-slate-400 max-w-xs text-center">{{ loadErrorMsg }}</p>
      <button v-if="src" class="mt-1 rounded-md border border-slate-300 px-4 py-1.5 text-xs text-slate-500 hover:bg-white transition" @click="loadPdf(src)">重试</button>
    </div>

    <div v-if="!src && !loading && !loadErrorMsg" class="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-[#e8e8e8]">
      <div class="rounded-xl bg-slate-200/80 p-5">
        <svg class="h-12 w-12 text-slate-400" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" d="M3.98 8.223A10.477 10.477 0 001.934 12c1.292 4.338 5.31 7.5 10.066 7.5.993 0 1.953-.138 2.863-.395M6.228 6.228A10.45 10.45 0 0112 4.5c4.756 0 8.773 3.162 10.065 7.498a10.523 10.523 0 01-4.293 5.774M6.228 6.228L3 3m3.228 3.228l3.65 3.65m7.894 7.894L21 21m-3.228-3.228l-3.65-3.65m0 0a3 3 0 10-4.243-4.243m4.242 4.242L9.88 9.88" />
        </svg>
      </div>
      <p class="text-sm font-medium text-slate-600">暂无预览</p>
      <p class="text-xs text-slate-400 max-w-xs text-center">PDF 尚未生成或该文档类型不支持在线预览。请点击左侧按钮下载原文件进行查看。</p>
    </div>
  </div>
</template>

<script setup>
import { nextTick, onMounted, ref, watch } from 'vue'
import axios from 'axios'

const props = defineProps({
  src: { type: String, default: null },
  page: { type: Number, default: 1 },
  highlight: { type: String, default: '' },
})

const emit = defineEmits(['page-change', 'loaded', 'load-error'])

const container = ref(null)
const canvasRefs = ref([])
const textLayerRefs = ref([])
const pageWrappers = ref([])
const numPages = ref(0)
const loading = ref(false)
const loadErrorMsg = ref('')

let pdfDoc = null
let pdfjsModule = null

async function loadPdf(url) {
  if (!url) return
  loading.value = true
  loadErrorMsg.value = ''
  canvasRefs.value = []
  textLayerRefs.value = []
  pageWrappers.value = []
  numPages.value = 0
  try {
    pdfjsModule = await import('pdfjs-dist')
    pdfjsModule.GlobalWorkerOptions.workerSrc = new URL(
      'pdfjs-dist/build/pdf.worker.min.mjs',
      import.meta.url
    ).toString()
    // Fetch PDF as ArrayBuffer via axios to avoid Range request / CORS / auth issues
    let pdfData
    try {
      const resp = await axios.get(url, { responseType: 'arraybuffer', withCredentials: true })
      pdfData = resp.data
    } catch (fetchErr) {
      // Fallback: let pdfjs try the URL directly
      pdfData = url
    }
    const loadingTask = typeof pdfData === 'string'
      ? pdfjsModule.getDocument({ url: pdfData, withCredentials: true })
      : pdfjsModule.getDocument({ data: pdfData })
    pdfDoc = await loadingTask.promise
    numPages.value = pdfDoc.numPages
    canvasRefs.value = new Array(pdfDoc.numPages)
    textLayerRefs.value = new Array(pdfDoc.numPages)
    pageWrappers.value = new Array(pdfDoc.numPages)
    emit('loaded', pdfDoc.numPages)
    await nextTick()
    await renderAllPages()
  } catch (e) {
    console.error('PdfViewer load error', e)
    loadErrorMsg.value = e?.name === 'MissingPDFException'
      ? 'PDF 文件不存在，可能尚未生成或已被清理'
      : 'PDF 加载失败：' + (e?.message || '未知错误')
    emit('load-error', e)
  } finally {
    loading.value = false
  }
}

async function renderAllPages() {
  if (!pdfDoc || !container.value) return
  const containerWidth = container.value.clientWidth - 32
  let firstHighlightScrolled = false

  for (let i = 1; i <= pdfDoc.numPages; i++) {
    const cvs = canvasRefs.value[i - 1]
    if (!cvs) continue
    try {
      const page = await pdfDoc.getPage(i)
      const unscaled = page.getViewport({ scale: 1.0 })
      const fitScale = Math.min(containerWidth / unscaled.width, 3)
      const viewport = page.getViewport({ scale: fitScale })
      cvs.width = viewport.width
      cvs.height = viewport.height
      const ctx = cvs.getContext('2d')
      await page.render({ canvasContext: ctx, viewport }).promise

      // Render text layer for keyword highlighting
      const textLayerDiv = textLayerRefs.value[i - 1]
      const wrapper = pageWrappers.value[i - 1]
      if (textLayerDiv && wrapper) {
        wrapper.style.width = viewport.width + 'px'
        wrapper.style.height = viewport.height + 'px'
        textLayerDiv.innerHTML = ''
        textLayerDiv.style.width = viewport.width + 'px'
        textLayerDiv.style.height = viewport.height + 'px'
        try {
          const textContent = await page.getTextContent()
          const textLayer = new pdfjsModule.TextLayer({
            textContentSource: textContent,
            container: textLayerDiv,
            viewport,
          })
          await textLayer.render()
          // Apply keyword highlighting
          if (props.highlight) {
            highlightKeywordInLayer(textLayerDiv, props.highlight)
          }
        } catch (textErr) {
          console.warn(`Text layer page ${i} error`, textErr)
        }
      }
    } catch (e) {
      console.error(`Render page ${i} error`, e)
    }
  }

  // 渲染完成后跳转：优先找到 text layer 中实际包含关键词的页面
  await nextTick()
  let scrolled = false

  // 1) 优先：滚动到 text layer 中第一个关键词高亮处
  if (props.highlight) {
    for (const div of textLayerRefs.value) {
      if (!div) continue
      const mark = div.querySelector('.pdf-keyword-hl')
      if (mark) {
        mark.scrollIntoView({ behavior: 'smooth', block: 'center' })
        scrolled = true
        break
      }
    }
  }

  // 2) 兜底：如果 text layer 没找到关键词，跳到后端指定的页码
  if (!scrolled && props.page >= 1 && props.page <= pdfDoc.numPages) {
    const wrapper = pageWrappers.value[props.page - 1]
    if (wrapper) {
      wrapper.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }
  }
}

function highlightKeywordInLayer(layerDiv, keyword) {
  if (!keyword) return false
  const lowerKw = keyword.toLowerCase()
  let found = false
  const spans = layerDiv.querySelectorAll('span')
  spans.forEach((span) => {
    const text = span.textContent || ''
    const lowerText = text.toLowerCase()
    const idx = lowerText.indexOf(lowerKw)
    if (idx >= 0) {
      found = true
      const before = text.slice(0, idx)
      const match = text.slice(idx, idx + keyword.length)
      const after = text.slice(idx + keyword.length)
      span.innerHTML = ''
      if (before) span.appendChild(document.createTextNode(before))
      const mark = document.createElement('mark')
      mark.className = 'pdf-keyword-hl'
      mark.textContent = match
      span.appendChild(mark)
      if (after) span.appendChild(document.createTextNode(after))
    }
  })
  return found
}

watch(() => props.src, (url) => { loadPdf(url) })
watch(() => props.highlight, () => {
  if (pdfDoc && numPages.value > 0) {
    textLayerRefs.value.forEach((div) => {
      if (div) {
        div.querySelectorAll('.pdf-keyword-hl').forEach((m) => {
          m.replaceWith(m.textContent)
        })
      }
    })
    if (props.highlight) {
      let scrolled = false
      textLayerRefs.value.forEach((div) => {
        if (div) {
          const found = highlightKeywordInLayer(div, props.highlight)
          if (found && !scrolled) {
            scrolled = true
            nextTick().then(() => {
              const mark = div.querySelector('.pdf-keyword-hl')
              if (mark) mark.scrollIntoView({ behavior: 'smooth', block: 'center' })
            })
          }
        }
      })
    }
  }
})

onMounted(() => { if (props.src) loadPdf(props.src) })
</script>

<style scoped>
.pdf-page-wrapper {
  position: relative;
}
.pdf-page-wrapper canvas {
  display: block;
}
.textLayer {
  position: absolute;
  top: 0;
  left: 0;
  overflow: hidden;
  opacity: 0.3;
  line-height: 1;
}
.textLayer :deep(span) {
  position: absolute;
  white-space: pre;
  color: transparent;
  pointer-events: all;
  cursor: text;
}
.textLayer :deep(.pdf-keyword-hl) {
  color: transparent;
  background: rgba(255, 180, 0, 0.5);
  border-radius: 2px;
  padding: 2px 0;
  box-shadow: 0 0 0 2px rgba(255, 180, 0, 0.35);
}
</style>
