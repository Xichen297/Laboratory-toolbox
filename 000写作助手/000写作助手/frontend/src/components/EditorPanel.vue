<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { useWorkspaceStore } from '@/stores/workspace'
import { highlightMarkdown } from '@/editor/highlight'
import { citationKey } from '@/api/papers'
import type { Paper } from '@/api/papers'
import CitationSelector from '@/components/CitationSelector.vue'
import SelectionToolbar from '@/components/SelectionToolbar.vue'

const emit = defineEmits<{
  (e: 'scroll', p: { scrollTop: number; scrollHeight: number; clientHeight: number; sourceLine: number }): void
}>()

const store = useWorkspaceStore()

const textareaRef = ref<HTMLTextAreaElement>()
const inputWrapRef = ref<HTMLDivElement>()
const mirrorRef = ref<HTMLDivElement>()
const mirrorTextRef = ref<HTMLSpanElement>()
const lineMirrorRef = ref<HTMLDivElement>()

/** 编辑器颜色设置（JSON 可自定义，键名参考 VS Code） */
const editorSettings = computed(() => store.editorSettings)
const wordWrap = computed(() => editorSettings.value['editor.wordWrap'])
const panelStyle = computed(() => {
  const s = editorSettings.value
  const tc = s.tokenColors
  return {
    '--ed-fg': s['editor.foreground'] || 'var(--text-primary)',
    '--ed-bg': s['editor.background'] || 'transparent',
    '--ed-caret': s['editorCursor.foreground'] || 'var(--accent)',
    '--ed-selection': s['editor.selectionBackground'] || 'rgba(74, 158, 255, 0.3)',
    '--ed-ln': s['editorLineNumber.foreground'] || 'var(--placeholder)',
    '--ed-ln-active': s['editorLineNumber.activeForeground'] || 'var(--text-primary)',
    '--ed-fs': `${s['editor.fontSize']}px`,
    '--tk-heading': tc.heading,
    '--tk-bold': tc.bold,
    '--tk-italic': tc.italic,
    '--tk-inline-code': tc.inlineCode,
    '--tk-code-block': tc.codeBlock,
    '--tk-math': tc.math,
    '--tk-link': tc.link,
    '--tk-quote': tc.quote,
    '--tk-list': tc.listMarker,
    '--tk-comment': tc.comment,
  }
})

/** 语法着色层 HTML（textarea 文字透明，颜色由该层提供） */
const highlightRef = ref<HTMLDivElement>()
const highlightedHtml = computed(() => highlightMarkdown(store.content, editorSettings.value.tokenColors))

/** 源码行与光标所在行（行号高亮） */
const contentLines = computed(() => store.content.split('\n'))
const activeLine = computed(() => store.content.slice(0, store.caretIndex).split('\n').length)

/** 行号：随内容行数变化，滚动与编辑区同步 */
const gutterRef = ref<HTMLDivElement>()
const lineNumbers = computed(() => contentLines.value.map((_, i) => i + 1))

/** 换行时每条源码行占用的实际高度，用于让行号栏跟随软换行 */
const gutterHeights = ref<number[]>([])
function measureLineHeights() {
  const mirror = lineMirrorRef.value
  if (!mirror) return
  const next = Array.from(mirror.children).map((child) => (child as HTMLElement).offsetHeight)
  if (next.join(',') !== gutterHeights.value.join(',')) {
    gutterHeights.value = next
  }
}
watch(
  [contentLines, wordWrap, () => editorSettings.value['editor.fontSize']],
  () => nextTick(measureLineHeights),
)

function gutterLineStyle(index: number) {
  const height = gutterHeights.value[index]
  return height && Math.abs(height - 23.8) > 0.5 ? { height: `${height}px` } : undefined
}

function syncGutter() {
  const ta = textareaRef.value
  const gutter = gutterRef.value
  if (ta && gutter && gutter.scrollTop !== ta.scrollTop) {
    gutter.scrollTop = ta.scrollTop
  }
}

/** 着色层与行号栏跟随编辑区滚动（横向滚动也同步，配合关闭自动换行） */
function syncOverlays() {
  const ta = textareaRef.value
  if (!ta) return
  const gutter = gutterRef.value
  if (gutter) gutter.scrollTop = ta.scrollTop
  const hl = highlightRef.value
  if (hl) {
    hl.scrollTop = ta.scrollTop
    hl.scrollLeft = ta.scrollLeft
  }
}

function onWheel(e: WheelEvent) {
  if (editorSettings.value['editor.mouseWheelZoom'] && e.ctrlKey) {
    e.preventDefault()
    store.zoomEditorFont(e.deltaY < 0 ? 1 : -1)
  }
}

let wrapResizeObserver: ResizeObserver | undefined

onMounted(() => {
  store.fetchEditorSettings()
  textareaRef.value?.addEventListener('wheel', onWheel, { passive: false })
  nextTick(measureLineHeights)
  if (inputWrapRef.value && 'ResizeObserver' in window) {
    wrapResizeObserver = new ResizeObserver(() => measureLineHeights())
    wrapResizeObserver.observe(inputWrapRef.value)
  }
})

onBeforeUnmount(() => {
  textareaRef.value?.removeEventListener('wheel', onWheel)
  wrapResizeObserver?.disconnect()
})

const showCitation = ref(false)
const popupPos = ref({ x: 0, y: 0 })
const popupKeyword = ref('')

/** 程序化滚动标记：滚动目标是外部驱动（跳转/预览联动）时，不覆盖 store 光标 */
let programmaticScroll = false

function syncCaret() {
  const ta = textareaRef.value
  if (ta) store.setCaretIndex(ta.selectionStart)
}

function onInput(e: Event) {
  hideSelectionToolbar()
  store.setContent((e.target as HTMLTextAreaElement).value)
  syncCaret()
  checkPopup()
  nextTick(syncOverlays)
}

function onKeyUp(e: KeyboardEvent) {
  if (e.key === 'Escape') {
    closePopup()
    hideSelectionToolbar()
    return
  }
  hideSelectionToolbar()
  syncCaret()
  checkPopup()
}

/** 计算当前视口顶部对应的 Markdown 源码行号 */
function getVisibleLine(): number {
  const ta = textareaRef.value
  const mirror = lineMirrorRef.value
  if (!ta || !mirror || mirror.children.length === 0) return 1

  // 内容坐标 = 滚动位置 + 顶部内边距；找最后一条起点不超过该坐标的源码行
  const target = ta.scrollTop + 15
  let low = 0
  let high = mirror.children.length - 1
  let result = 0
  const mirrorTop = mirror.getBoundingClientRect().top
  while (low <= high) {
    const mid = (low + high) >> 1
    const top = (mirror.children[mid] as HTMLElement).getBoundingClientRect().top - mirrorTop
    if (top <= target + 1) {
      result = mid
      low = mid + 1
    } else {
      high = mid - 1
    }
  }
  return result + 1
}

function onEditorScroll() {
  const ta = textareaRef.value
  if (!ta) return
  syncGutter()
  syncOverlays()
  // 滚动时让选区工具条跟随选区重新定位（选区滚出可视区则隐藏）
  refreshSelectionToolbar()
  // 程序化滚动不要反向驱动预览，也不要覆盖外部设定的光标
  if (programmaticScroll) {
    programmaticScroll = false
    return
  }
  syncCaret()
  emit('scroll', {
    scrollTop: ta.scrollTop,
    scrollHeight: ta.scrollHeight,
    clientHeight: ta.clientHeight,
    sourceLine: getVisibleLine(),
  })
}

/** 按比例滚动编辑区（预览区滚动 / 大纲跳转触发）；目标与当前位置相同则不设标记 */
function scrollToRatio(ratio: number) {
  const ta = textareaRef.value
  if (!ta) return
  const max = ta.scrollHeight - ta.clientHeight
  const target = max > 0 ? ratio * max : 0
  if (Math.abs(ta.scrollTop - target) < 0.5) return
  programmaticScroll = true
  ta.scrollTop = target
  syncGutter()
  syncOverlays()
}

/** 滚动到指定 Markdown 源码行（预览反向同步） */
function scrollToLine(line: number) {
  const ta = textareaRef.value
  const mirror = lineMirrorRef.value
  if (!ta || !mirror || mirror.children.length === 0) return
  const index = Math.max(0, Math.min(contentLines.value.length - 1, Math.round(line) - 1))
  const child = mirror.children[index] as HTMLElement
  const relativeTop = child.getBoundingClientRect().top - mirror.getBoundingClientRect().top
  const max = ta.scrollHeight - ta.clientHeight
  const target = Math.max(0, Math.min(relativeTop - 14, max))
  if (Math.abs(ta.scrollTop - target) < 0.5) return
  programmaticScroll = true
  ta.scrollTop = target
  syncGutter()
  syncOverlays()
}

/** 按文档字符偏移滚动编辑区（大纲跳转：光标行居中） */
function scrollToChar(char: number) {
  const ta = textareaRef.value
  const mirror = mirrorRef.value
  const mirrorText = mirrorTextRef.value
  if (!ta || !mirror || !mirrorText) return
  mirrorText.textContent = store.content.slice(0, char)
  const max = ta.scrollHeight - ta.clientHeight
  const target = Math.max(0, Math.min(mirror.offsetHeight - ta.clientHeight / 2, max))
  if (Math.abs(ta.scrollTop - target) < 0.5) return
  programmaticScroll = true
  ta.scrollTop = target
  syncGutter()
  syncOverlays()
}

function closePopup() {
  showCitation.value = false
}

function onBlur() {
  closePopup()
  hideSelectionToolbar()
}

function checkPopup() {
  const ta = textareaRef.value
  if (!ta) return
  const caret = ta.selectionStart
  const before = ta.value.slice(0, caret)
  const wordStart = Math.max(before.lastIndexOf(' '), before.lastIndexOf('\n')) + 1
  const word = before.slice(wordStart)
  const atIdx = word.lastIndexOf('@')
  if (atIdx >= 0) {
    const kw = word.slice(atIdx + 1)
    if (!/\s/.test(kw)) {
      openPopup(kw)
      return
    }
  }
  closePopup()
}

function openPopup(keyword: string) {
  const ta = textareaRef.value
  const mirror = mirrorRef.value
  const mirrorText = mirrorTextRef.value
  if (!ta || !mirror || !mirrorText) return
  mirrorText.textContent = ta.value.slice(0, ta.selectionStart)
  const rect = ta.getBoundingClientRect()
  const x = Math.min(rect.left + mirrorText.offsetWidth + 8, window.innerWidth - 320)
  const y = rect.top + mirror.offsetHeight - ta.scrollTop + 8
  popupPos.value = { x, y }
  popupKeyword.value = keyword
  showCitation.value = true
}

function onSelectCitation(p: Paper) {
  const token = `[@${citationKey(p)}]`
  store.insertCitation(token)
  closePopup()
  ElMessage.success('引用插入成功')
  nextTick(() => {
    const ta = textareaRef.value
    if (ta) {
      ta.focus()
      ta.setSelectionRange(store.caretIndex, store.caretIndex)
    }
  })
}

/* ---------- 选中文字浮动工具条（AI润色 / 扩写 / 总结 / 翻译 / 上传到对话） ---------- */

/** 选区首行起点 / 末行终点的视口坐标 + 选中文本；工具条自行贴合定位 */
interface SelToolbarState {
  startX: number
  startY: number
  endX: number
  endY: number
  text: string
}

const selToolbar = ref<SelToolbarState | null>(null)
let selTimer: number | undefined

function onMouseUp() {
  window.clearTimeout(selTimer)
  hideSelectionToolbar()
  // 拖选结束后延时弹出，让"点击"场景（空选区）自然落空
  selTimer = window.setTimeout(showSelectionToolbar, 300)
}

/** 按当前选区 + 滚动位置计算选区首尾锚点；选区滚出可视范围时返回 null */
function computeSelToolbarPos(ta: HTMLTextAreaElement): SelToolbarState | null {
  const mirrorText = mirrorTextRef.value
  if (!mirrorText) return null
  const start = ta.selectionStart
  const end = ta.selectionEnd
  const text = ta.value.slice(start, end).trim()
  if (start >= end || !text) return null

  const rect = ta.getBoundingClientRect()
  // 首行起点：选中文本之前的镜像
  mirrorText.textContent = ta.value.slice(0, start)
  const startX = rect.left + mirrorText.offsetWidth
  const startY = rect.top + mirrorText.offsetHeight - ta.scrollTop
  // 末行终点：选中文本之后的镜像（光标所在行）
  mirrorText.textContent = ta.value.slice(0, end)
  const endX = rect.left + mirrorText.offsetWidth
  const endY = rect.top + mirrorText.offsetHeight - ta.scrollTop
  // 选区整体滚出编辑区可视范围时隐藏（上下留 20px 余量）
  if (startY > rect.height + 20 || endY < -20) return null
  return { startX, startY, endX, endY, text }
}

function showSelectionToolbar() {
  const ta = textareaRef.value
  if (!ta || showCitation.value) return
  selToolbar.value = computeSelToolbarPos(ta)
}

/** 滚动时跟随选区重新定位；滚出可视区隐藏，滚回时自动重新出现 */
function refreshSelectionToolbar() {
  const ta = textareaRef.value
  if (!ta) return
  selToolbar.value = computeSelToolbarPos(ta)
}

function hideSelectionToolbar() {
  window.clearTimeout(selTimer)
  selToolbar.value = null
}

function onSelectionAction(action: 'upload' | 'polish' | 'expand' | 'summarize' | 'translate') {
  const text = selToolbar.value?.text ?? ''
  hideSelectionToolbar()
  if (!text) return
  // 侧栏折叠时先自动展开，确保 AI 对话可见
  store.expandAssistant()
  if (action === 'upload') {
    store.setAiAttachment(text)
    ElMessage.success('已附加到 AI 对话框，输入需求后发送')
    return
  }
  const prompts: Record<string, string> = {
    polish: '请润色选中文字',
    expand: '请扩写选中文字',
    summarize: '请总结选中文字',
    translate: '请将选中文字翻译为英文',
  }
  store.requestAI(`${prompts[action]}：\n\n${text}`)
  ElMessage.success('已发送至 AI 助手')
}

/** 工具栏"插入引用"：在光标处键入 @ 并弹出引用选择器 */
function triggerCitationPopup() {
  const ta = textareaRef.value
  if (!ta) return
  const caret = store.caretIndex
  store.setContent(store.content.slice(0, caret) + '@' + store.content.slice(caret))
  store.setCaretIndex(caret + 1)
  nextTick(() => {
    if (!ta) return
    ta.focus()
    ta.setSelectionRange(caret + 1, caret + 1)
    checkPopup()
  })
}

function focus() {
  textareaRef.value?.focus()
}

defineExpose({ scrollToRatio, scrollToChar, scrollToLine, triggerCitationPopup, focus })
</script>

<template>
  <div class="editor-panel">
    <div class="editor-gutter" ref="gutterRef" aria-hidden="true">
      <div
        v-for="(n, index) in lineNumbers"
        :key="n"
        class="gutter-line"
        :class="{ active: n === activeLine }"
        :style="gutterLineStyle(index)"
      >{{ n }}</div>
    </div>
    <div ref="inputWrapRef" class="editor-input-wrap" :style="panelStyle">
      <div ref="highlightRef" class="editor-highlight" :class="{ 'no-wrap': !wordWrap }" aria-hidden="true" v-html="highlightedHtml"></div>
      <textarea
        ref="textareaRef"
        class="editor-input"
        :class="{ 'no-wrap': !wordWrap }"
        :wrap="wordWrap ? 'soft' : 'off'"
        :value="store.content"
        spellcheck="false"
        placeholder="在这里输入 Markdown... 输入 @ 插入引用"
        @input="onInput"
        @click="checkPopup"
        @mouseup="onMouseUp"
        @keyup="onKeyUp"
        @select="syncCaret"
        @scroll="onEditorScroll"
        @blur="onBlur"
      ></textarea>
      <div ref="mirrorRef" class="editor-mirror" :class="{ 'no-wrap': !wordWrap }" aria-hidden="true">
        <span ref="mirrorTextRef"></span>
      </div>
      <div ref="lineMirrorRef" class="editor-line-mirror" :class="{ 'no-wrap': !wordWrap }" aria-hidden="true">
        <div v-for="(line, index) in contentLines" :key="index">{{ line || '\u200b' }}</div>
      </div>
      <CitationSelector
        v-if="showCitation"
        :position="popupPos"
        :keyword="popupKeyword"
        @select="onSelectCitation"
      />
      <SelectionToolbar
        v-if="selToolbar"
        :anchor="{
          startX: selToolbar.startX,
          startY: selToolbar.startY,
          endX: selToolbar.endX,
          endY: selToolbar.endY,
        }"
        @action="onSelectionAction"
      />
    </div>
    <div class="editor-divider"></div>
  </div>
</template>

<style scoped>
.editor-panel {
  flex: 1;
  display: flex;
  min-width: 0;
}

.editor-input-wrap {
  position: relative;
  flex: 1;
  min-width: 0;
  background: var(--ed-bg, transparent);
  /* 裁剪镜像层向下延伸的高度，防止它撑大祖先的 scrollable overflow
     （否则 scrollIntoView 会让整个工作台跟着滚动）。引用弹层是 fixed，不受影响 */
  overflow: hidden;
}

.editor-gutter {
  flex: none;
  width: 52px;
  height: 100%;
  overflow: hidden;
  padding: 14px 0;
  text-align: right;
  user-select: none;
  background: var(--bg-panel);
  border-right: 1px solid var(--border-color);
}

.gutter-line {
  height: 23.8px;
  line-height: 23.8px;
  padding-right: 8px;
  font-family: var(--editor-font);
  font-size: 12px;
  color: var(--ed-ln, var(--placeholder));
}

.gutter-line.active {
  color: var(--ed-ln-active, var(--text-primary));
  font-weight: 600;
}

.editor-input {
  position: relative;
  z-index: 1;
  width: 100%;
  height: 100%;
  padding: 14px 16px;
  border: none;
  outline: none;
  resize: none;
  box-sizing: border-box;
  background: transparent;
  /* 文字透明：颜色由下方着色层提供，避免双层文字错位 */
  color: transparent;
  caret-color: var(--ed-caret, var(--accent));
  font-family: var(--editor-font);
  font-size: var(--ed-fs, 14px);
  line-height: 1.7;
  tab-size: 2;
}

.editor-input::selection {
  background: var(--ed-selection, rgba(74, 158, 255, 0.3));
  color: transparent;
}

.editor-input.no-wrap {
  white-space: pre;
  overflow-x: auto;
}

/* 语法着色层：与 textarea 完全相同的排版度量 */
.editor-highlight {
  position: absolute;
  inset: 0;
  padding: 14px 16px;
  box-sizing: border-box;
  overflow: hidden;
  pointer-events: none;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: var(--editor-font);
  font-size: var(--ed-fs, 14px);
  line-height: 1.7;
  tab-size: 2;
  color: var(--ed-fg, var(--text-primary));
}

.editor-highlight.no-wrap {
  white-space: pre;
}

.editor-highlight.no-wrap > span {
  white-space: pre;
}

.editor-input::placeholder {
  color: var(--placeholder);
}

/* 用于测量光标位置的隐藏镜像层（与 textarea 相同的字体与内边距） */
.editor-mirror {
  position: absolute;
  left: 0;
  top: 0;
  width: 100%;
  padding: 14px 16px;
  box-sizing: border-box;
  visibility: hidden;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: var(--editor-font);
  font-size: var(--ed-fs, 14px);
  line-height: 1.7;
  pointer-events: none;
}

.editor-mirror.no-wrap {
  white-space: pre;
  word-break: normal;
}

/* 逐行镜像：把 Markdown 源码行号映射到 textarea 的真实滚动坐标 */
.editor-line-mirror {
  position: absolute;
  inset: 0;
  padding: 14px 16px;
  box-sizing: border-box;
  overflow: hidden;
  visibility: hidden;
  pointer-events: none;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: var(--editor-font);
  font-size: var(--ed-fs, 14px);
  line-height: 1.7;
  tab-size: 2;
}

.editor-line-mirror > div {
  min-height: 1.7em;
}

.editor-line-mirror.no-wrap {
  white-space: pre;
  word-break: normal;
}

.editor-divider {
  flex: none;
  width: 1px;
  background: var(--border-color);
}
</style>
