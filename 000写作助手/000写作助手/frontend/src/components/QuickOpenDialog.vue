<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { Document, PriceTag, Picture } from '@element-plus/icons-vue'
import { useProjectStore } from '@/stores/project'
import { useWorkspaceStore } from '@/stores/workspace'
import type { ProjectFile } from '@/api/backend'

const project = useProjectStore()
const workspace = useWorkspaceStore()

const visible = ref(false)
const keyword = ref('')
const activeIndex = ref(0)
const inputRef = ref<HTMLInputElement>()

const OPENABLE = /\.(md|markdown|tex|txt|bib)$/i

const files = computed<ProjectFile[]>(() => {
  const proj = project.activeProject
  if (!proj) return []
  const kw = keyword.value.trim().toLowerCase()
  const list = proj.files.filter((f) => !f.is_dir && OPENABLE.test(f.path))
  if (!kw) return list.slice(0, 50)
  return list
    .filter((f) => f.path.toLowerCase().includes(kw))
    .slice(0, 50)
})

function open() {
  keyword.value = ''
  activeIndex.value = 0
  visible.value = true
  nextTick(() => inputRef.value?.focus())
}

function fileIcon(f: ProjectFile) {
  if (/\.bib$/i.test(f.path)) return PriceTag
  if (/\.(png|jpe?g|gif|svg|bmp|webp)$/i.test(f.path)) return Picture
  return Document
}

function choose(f?: ProjectFile) {
  const target = f ?? files.value[activeIndex.value]
  if (!target) return
  visible.value = false
  const active = project.activeProject
  if (!active) return
  project
    .loadFile(active.path, target.path)
    .then((content) => {
      workspace.setContent(content)
      workspace.setCaretIndex(0)
      workspace.markSaved()
    })
    .catch((e) => console.error('打开文件失败', e))
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'ArrowDown') {
    e.preventDefault()
    activeIndex.value = Math.min(activeIndex.value + 1, files.value.length - 1)
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    activeIndex.value = Math.max(activeIndex.value - 1, 0)
  } else if (e.key === 'Enter') {
    e.preventDefault()
    choose()
  } else if (e.key === 'Escape') {
    visible.value = false
  }
}

watch([keyword, visible], () => {
  activeIndex.value = 0
})

defineExpose({ open })
</script>

<template>
  <Teleport to="body">
    <div v-if="visible" class="quick-open-mask" @mousedown.self="visible = false">
      <div class="quick-open" @keydown="onKeydown">
        <input
          ref="inputRef"
          v-model="keyword"
          class="quick-open-input"
          placeholder="输入文件名快速打开（当前工程内 Markdown/Tex/Txt/Bib）…"
          spellcheck="false"
        />
        <div class="quick-open-list">
          <div
            v-for="(f, i) in files"
            :key="f.path"
            class="quick-open-item"
            :class="{ active: i === activeIndex }"
            :title="f.path"
            @click="choose(f)"
            @mousemove="activeIndex = i"
          >
            <el-icon class="qo-icon"><component :is="fileIcon(f)" /></el-icon>
            <span class="qo-name">{{ f.path }}</span>
            <span class="qo-size">{{ f.size }} B</span>
          </div>
          <div v-if="files.length === 0" class="qo-empty">
            {{ project.activeProject ? '没有匹配的文件' : '请先在左侧打开论文工程' }}
          </div>
        </div>
        <div class="quick-open-hint">↑↓ 选择 · Enter 打开 · Esc 关闭</div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.quick-open-mask {
  position: fixed;
  inset: 0;
  z-index: 3000;
  background: rgba(0, 0, 0, 0.35);
  display: flex;
  justify-content: center;
  align-items: flex-start;
  padding-top: 12vh;
}

.quick-open {
  width: 560px;
  max-width: 90vw;
  background: var(--bg-panel);
  border: 1px solid var(--border-color);
  border-radius: 8px;
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.25);
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.quick-open-input {
  border: none;
  outline: none;
  padding: 12px 14px;
  font-size: 14px;
  background: transparent;
  color: var(--text-primary);
  border-bottom: 1px solid var(--border-color);
  font-family: inherit;
}

.quick-open-list {
  max-height: 320px;
  overflow-y: auto;
}

.quick-open-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  font-size: 13px;
  color: var(--text-secondary);
  cursor: pointer;
}

.quick-open-item.active {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.qo-icon {
  flex: none;
}

.qo-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: var(--editor-font);
}

.qo-size {
  flex: none;
  font-size: 11px;
  color: var(--placeholder);
}

.qo-empty {
  padding: 20px;
  text-align: center;
  font-size: 12px;
  color: var(--placeholder);
}

.quick-open-hint {
  flex: none;
  padding: 6px 14px;
  font-size: 11px;
  color: var(--placeholder);
  border-top: 1px solid var(--border-color);
}
</style>
