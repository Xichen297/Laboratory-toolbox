<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useProjectStore } from '@/stores/project'
import { useWorkspaceStore } from '@/stores/workspace'
import { renderMarkdown, rendererRegistry } from '@/renderer'
import { API_BASE } from '@/api/backend'

const emit = defineEmits<{
  (e: 'scroll', p: { scrollTop: number; scrollHeight: number; clientHeight: number; sourceLine: number }): void
  (e: 'section', idx: number): void
}>()

const store = useWorkspaceStore()
const project = useProjectStore()

const previewRef = ref<HTMLElement>()

/** 已注册的真实转换引擎（预留：LaTeX→PDF / Word 渲染），reactive 保证运行时注册也会触发重渲染 */
const registry = reactive(rendererRegistry)
const converter = computed(() => registry[store.editorMode])
const contentLinesLength = computed(() => store.content.split('\n').length)

/** 只有 Markdown + 实时预览（或已注册转换引擎）时才走渲染管线 */
const htmlContent = computed(() => {
  if (converter.value) return converter.value.render(store.content)
  if (store.editorMode === 'md' && store.previewMode === 'preview') return renderMarkdown(store.content)
  return ''
})

const showRendered = computed(() => htmlContent.value !== '')
const showSource = computed(() => store.editorMode === 'tex' && store.previewMode === 'pdf')

const placeholderText = computed(() => {
  if (store.editorMode === 'tex' && store.previewMode === 'pdf') return 'PDF 预览'
  if (store.editorMode === 'word' || store.previewMode === 'word') return 'Word 渲染'
  return '实时预览'
})

let programmaticScroll = false

/** 计算预览视口顶部对应的源码行；块级锚点之间按像素比例插值 */
function getVisibleSourceLine(): number {
  const pv = previewRef.value
  if (!pv) return 1
  const anchors = Array.from(pv.querySelectorAll<HTMLElement>('[data-line]'))
    .map((el) => ({
      line: Number(el.dataset.line || 0),
      top: el.getBoundingClientRect().top - pv.getBoundingClientRect().top,
    }))
    .filter((item) => item.line > 0)
  if (anchors.length === 0) return 1

  const target = 16
  if (target <= anchors[0].top) return 1
  for (let i = 0; i < anchors.length; i++) {
    const current = anchors[i]
    const next = anchors[i + 1]
    if (!next || target < next.top) {
      if (target < current.top) return Math.max(1, current.line - 1)
      if (!next) return current.line
      const span = next.top - current.top
      const progress = span > 0 ? (target - current.top) / span : 0
      const interpolated = current.line + (next.line - current.line) * progress
      return Math.max(current.line, Math.round(interpolated))
    }
  }
  return anchors[anchors.length - 1].line
}

function onPreviewScroll() {
  const pv = previewRef.value
  if (!pv) return
  if (programmaticScroll) {
    programmaticScroll = false
    return
  }
  emit('scroll', {
    scrollTop: pv.scrollTop,
    scrollHeight: pv.scrollHeight,
    clientHeight: pv.clientHeight,
    sourceLine: getVisibleSourceLine(),
  })
  scheduleSectionCheck()
}

// rAF 节流：预览滚动时找出顶部可见的标题，通知编辑区同步光标/大纲
let rafId = 0
function scheduleSectionCheck() {
  if (rafId) return
  rafId = requestAnimationFrame(() => {
    rafId = 0
    checkVisibleSection()
  })
}

function checkVisibleSection() {
  const pv = previewRef.value
  if (!pv || store.editorMode !== 'md') return
  // 循环外统一读一次容器位置，避免每帧对每个标题强制布局
  const pvTop = pv.getBoundingClientRect().top
  const heads = pv.querySelectorAll<HTMLElement>('[id^="sec-"]')
  let idx = 0
  for (let i = 0; i < heads.length; i++) {
    if (heads[i].getBoundingClientRect().top - pvTop <= 40) {
      idx = i
    } else {
      break
    }
  }
  emit('section', idx)
}

function scrollToRatio(ratio: number) {
  const pv = previewRef.value
  if (!pv) return
  const max = pv.scrollHeight - pv.clientHeight
  const target = max > 0 ? ratio * max : 0
  if (Math.abs(pv.scrollTop - target) < 0.5) return
  programmaticScroll = true
  pv.scrollTop = target
}

/** 按源码行同步：优先用渲染器注入的 data-line，块内按相邻锚点比例定位 */
function scrollToSourceLine(line: number) {
  const pv = previewRef.value
  if (!pv) return
  const anchors = Array.from(pv.querySelectorAll<HTMLElement>('[data-line]'))
    .map((el) => ({ el, line: Number(el.dataset.line || 0) }))
    .filter((item) => item.line > 0)
    .sort((a, b) => a.line - b.line)
  if (anchors.length === 0) {
    const total = Math.max(1, contentLinesLength.value - 1)
    scrollToRatio(total > 0 ? (Math.max(1, line) - 1) / total : 0)
    return
  }

  let index = anchors.findIndex((item) => item.line > Math.max(1, line))
  if (index < 0) index = anchors.length
  const nextIndex = index
  const currentIndex = Math.max(0, nextIndex - 1)
  const current = anchors[currentIndex]
  const next = anchors[nextIndex]
  const pvTop = pv.getBoundingClientRect().top
  const currentTop = current.el.getBoundingClientRect().top - pvTop + pv.scrollTop
  let target = currentTop - 16

  if (next && next.line > current.line) {
    const progress = (Math.max(1, line) - current.line) / (next.line - current.line)
    const nextTop = next.el.getBoundingClientRect().top - pvTop + pv.scrollTop
    target = currentTop + progress * (nextTop - currentTop) - 16
  }

  const max = pv.scrollHeight - pv.clientHeight
  target = Math.max(0, Math.min(target, max))
  if (Math.abs(pv.scrollTop - target) < 0.5) return
  programmaticScroll = true
  pv.scrollTop = target
}

function scrollToHeading(idx: number) {
  const pv = previewRef.value
  if (!pv) return
  const el = pv.querySelector<HTMLElement>(`#sec-${idx}`)
  if (el) {
    // 只滚动预览区自身：scrollIntoView 会连带滚动所有可滚动祖先，
    // 而镜像层会把 workspace 的 scrollable overflow 撑大，导致整页漂移
    const top = el.getBoundingClientRect().top - pv.getBoundingClientRect().top + pv.scrollTop
    pv.scrollTo({ top, behavior: 'smooth' })
    return
  }
  // 非渲染格式下没有 sec-N 锚点：按大纲比例近似定位
  const total = store.outline.length
  if (total > 0) scrollToRatio(idx / total)
}

defineExpose({ scrollToRatio, scrollToSourceLine, scrollToHeading })

/* ---------- 预览增强：相对路径图片解析到工程文件 + mermaid 图表渲染 ---------- */

let mermaidReady: Promise<any> | null = null
async function getMermaid(): Promise<any> {
  if (!mermaidReady) {
    mermaidReady = import('mermaid').then((m) => {
      const mermaid = m.default
      mermaid.initialize({ startOnLoad: false, securityLevel: 'loose', theme: 'neutral' })
      return mermaid
    })
  }
  return mermaidReady
}

/** 把渲染后的相对路径 img 解析为后端文件接口（md 与图片文件夹同级即可显示） */
function resolveImages(root: HTMLElement) {
  const active = project.activeProject
  const imgs = root.querySelectorAll<HTMLImageElement>('img')
  imgs.forEach((img) => {
    const raw = img.getAttribute('src') || ''
    if (!raw || /^(https?:|data:|blob:)/i.test(raw)) return
    if (!active) return
    const src = raw.replace(/^\.\//, '')
    // 相对路径基于当前 md 文件所在目录解析；纯文件名也在该目录下
    let dir = ''
    const cf = active.currentFile
    if (cf && cf.includes('/')) dir = cf.slice(0, cf.lastIndexOf('/') + 1)
    const filename = dir + src.replace(/^\//, '')
    const url = `${API_BASE}/project/raw?path=${encodeURIComponent(active.path)}&filename=${encodeURIComponent(filename)}`
    img.setAttribute('src', url)
    img.setAttribute('loading', 'lazy')
  })
}

async function renderMermaidDiagrams(root: HTMLElement) {
  const nodes = Array.from(root.querySelectorAll<HTMLElement>('.mermaid'))
  if (nodes.length === 0) return
  try {
    const mermaid = await getMermaid()
    await mermaid.run({ nodes, suppressErrors: true })
  } catch {
    // 语法错误等：保留源码文本，不阻塞预览
  }
}

watch(htmlContent, () => {
  nextTick(async () => {
    const pv = previewRef.value
    if (!pv) return
    const body = pv.querySelector<HTMLElement>('.markdown-body')
    if (!body) return
    resolveImages(body)
    await renderMermaidDiagrams(body)
  })
})

onBeforeUnmount(() => {
  if (rafId) cancelAnimationFrame(rafId)
})
</script>

<template>
  <div ref="previewRef" class="preview-pane" @scroll="onPreviewScroll">
    <div v-if="showRendered" class="markdown-body" v-html="htmlContent"></div>
    <div v-else-if="showSource" class="source-view">
      <div class="source-hint">
        {{ placeholderText }}：转换引擎接入后在此渲染（rendererRegistry 预留接口）
      </div>
      <pre class="source-pre">{{ store.content }}</pre>
    </div>
    <div v-else class="source-view">
      <div class="source-hint">
        {{ placeholderText }}：转换引擎接入后在此渲染（rendererRegistry 预留接口）
      </div>
    </div>
  </div>
</template>

<style scoped>
.preview-pane {
  flex: 1;
  min-width: 0;
  overflow-y: auto;
  border-left: 1px solid var(--border-color);
}

.markdown-body {
  position: relative;
  padding-left: 48px;
}

/* 源码行号（由 renderer 注入 data-line） */
.markdown-body [data-line] {
  position: relative;
}

.markdown-body [data-line]::before {
  content: attr(data-line);
  position: absolute;
  left: -40px;
  top: 0.15em;
  font-size: 11px;
  line-height: 1.7;
  font-family: var(--editor-font);
  color: var(--placeholder);
  user-select: none;
}

/* mermaid 图表 */
.markdown-body .mermaid {
  display: flex;
  justify-content: center;
  padding: 10px 0;
  background: var(--bg-panel);
  border: 1px solid var(--border-color);
  border-radius: 6px;
  overflow-x: auto;
}

.markdown-body .mermaid svg {
  max-width: 100%;
  height: auto;
}

/* 图片自适应预览宽度 */
.markdown-body img {
  max-width: 100%;
  height: auto;
}

.source-view {
  padding: 16px 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.source-hint {
  padding: 10px 14px;
  font-size: 12px;
  color: var(--text-secondary);
  background: var(--bg-quote);
  border: 1px dashed var(--border-color);
  border-radius: 6px;
}

.source-pre {
  margin: 0;
  padding: 12px 14px;
  overflow-x: auto;
  font-family: var(--editor-font);
  font-size: 13px;
  line-height: 1.7;
  color: var(--text-primary);
  background: var(--bg-pre);
  border: 1px solid var(--border-color);
  border-radius: 6px;
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
