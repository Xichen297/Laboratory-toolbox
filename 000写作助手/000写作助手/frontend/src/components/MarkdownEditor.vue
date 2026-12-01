<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useWorkspaceStore, type EditorMode, type PreviewMode } from '@/stores/workspace'
import EditorPanel from '@/components/EditorPanel.vue'
import PreviewPanel from '@/components/PreviewPanel.vue'
import Toolbar from '@/components/Toolbar.vue'

const store = useWorkspaceStore()

const editorRef = ref<InstanceType<typeof EditorPanel>>()
const previewRef = ref<InstanceType<typeof PreviewPanel>>()

const editorMode = computed({
  get: () => store.editorMode,
  set: (v: string | number | boolean) => store.setEditorMode(v as EditorMode),
})

const previewMode = computed({
  get: () => store.previewMode,
  set: (v: string | number | boolean) => store.setPreviewMode(v as PreviewMode),
})

/* ---------- 编辑区 ↔ 预览区双向同步滚动 ----------
   双方都按 Markdown 源码行号定位，避免总高度比例差异导致章节错位。
   程序化滚动不反向广播，防止 E↔P 互相拉动；
   仅在大纲跳转的平滑动画期间抑制 P→E，避免动画中间帧拉动编辑器。 */

interface ScrollInfo {
  scrollTop: number
  scrollHeight: number
  clientHeight: number
  sourceLine: number
}

let suppressEditorFromPreview = false
let suppressTimer: number | undefined

function suppressPreviewFeedback() {
  suppressEditorFromPreview = true
  window.clearTimeout(suppressTimer)
  suppressTimer = window.setTimeout(() => (suppressEditorFromPreview = false), 700)
}

function onEditorScroll(p: ScrollInfo) {
  previewRef.value?.scrollToSourceLine(p.sourceLine)
}

function onPreviewScroll(p: ScrollInfo) {
  if (suppressEditorFromPreview) return
  editorRef.value?.scrollToLine(p.sourceLine)
}

/** 预览滚动到某章节：同步编辑器光标，让论文目录高亮跟随 */
function onPreviewSection(idx: number) {
  if (suppressEditorFromPreview) return
  const item = store.outline[idx]
  if (item) store.setCaretIndex(item.char)
}

/* ---------- 论文目录跳转：编辑区 + 预览区 + 大纲三处联动 ---------- */

watch(
  () => store.scrollTarget,
  (idx) => {
    if (idx === null) return
    const item = store.outline[idx]
    if (!item) return
    nextTick(() => {
      suppressPreviewFeedback()
      editorRef.value?.scrollToChar(item.char)
      previewRef.value?.scrollToHeading(idx)
      store.clearScrollTarget()
    })
  },
)

function onInsertCitation() {
  editorRef.value?.triggerCitationPopup()
}
</script>

<template>
  <div class="markdown-editor">
    <div class="editor-header">
      <div class="panel-header editor-title">Writing Editor</div>
      <div class="editor-status">
        <span class="editor-status-item save-state" :class="{ dirty: store.isDirty }">
          <span class="save-dot"></span>{{ store.isDirty ? '未保存' : '已保存' }}
        </span>
        <span class="editor-status-item">章节：{{ store.currentSection }}</span>
        <span class="editor-status-item">{{ store.wordCount }} words</span>
        <span class="editor-status-item">引用：{{ store.citationCount }}</span>
        <span class="editor-status-item editor-progress-item">
          完成度
          <el-progress
            class="editor-progress"
            :percentage="store.progress"
            :stroke-width="6"
            :show-text="false"
          />
          {{ store.progress }}%
        </span>
      </div>
    </div>
    <div class="toolbar-row">
      <Toolbar @insert-citation="onInsertCitation" />
      <div class="format-switch">
        <el-segmented
          v-model="editorMode"
          size="small"
          :options="[
            { label: 'MD', value: 'md' },
            { label: 'LaTeX', value: 'tex' },
            { label: 'Word', value: 'word' },
          ]"
        />
        <el-segmented
          v-model="previewMode"
          size="small"
          :options="[
            { label: '实时预览', value: 'preview' },
            { label: 'PDF', value: 'pdf' },
            { label: 'Word', value: 'word' },
          ]"
        />
      </div>
    </div>
    <div class="editor-body">
      <EditorPanel ref="editorRef" @scroll="onEditorScroll" />
      <PreviewPanel ref="previewRef" @scroll="onPreviewScroll" @section="onPreviewSection" />
    </div>
  </div>
</template>

<style scoped>
.markdown-editor {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-width: 0;
}

.editor-header {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: var(--bg-header);
  border-bottom: 1px solid var(--border-color);
}

.editor-title {
  border-bottom: none;
}

.editor-status {
  flex: none;
  display: flex;
  align-items: center;
  gap: 14px;
  padding-right: 14px;
  font-size: 12px;
  color: var(--text-secondary);
  white-space: nowrap;
}

.editor-progress-item {
  display: flex;
  align-items: center;
  gap: 6px;
}

.editor-progress {
  width: 70px;
}

.save-state {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.save-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #67c23a;
  transition: background 0.15s;
}

.save-state.dirty .save-dot {
  background: #e6a23c;
}

.save-state.dirty {
  color: #e6a23c;
}

.toolbar-row {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid var(--border-color);
  background: var(--bg-panel);
}

.format-switch {
  display: flex;
  align-items: center;
  gap: 8px;
  padding-right: 12px;
}

.editor-body {
  flex: 1;
  display: flex;
  min-height: 0;
}
</style>
