<script setup lang="ts">
import { useWorkspaceStore } from '@/stores/workspace'

const emit = defineEmits<{
  (e: 'insert-citation'): void
}>()

const store = useWorkspaceStore()

const AI_ACTIONS: { label: string; build: () => string }[] = [
  { label: 'AI润色', build: () => `请润色当前章节「${store.currentSection}」：\n\n${store.currentSectionText}` },
  { label: '扩写', build: () => `请扩写当前章节「${store.currentSection}」：\n\n${store.currentSectionText}` },
  { label: '总结', build: () => `请总结当前章节「${store.currentSection}」的要点` },
  { label: '翻译', build: () => `请将当前章节「${store.currentSection}」翻译为英文` },
]

function ask(action: (typeof AI_ACTIONS)[number]) {
  store.requestAI(action.build())
}
</script>

<template>
  <div class="editor-toolbar">
    <el-button size="small" type="primary" plain @click="emit('insert-citation')">插入引用</el-button>
    <el-divider direction="vertical" />
    <el-button
      v-for="a in AI_ACTIONS"
      :key="a.label"
      size="small"
      text
      bg
      @click="ask(a)"
    >
      {{ a.label }}
    </el-button>
  </div>
</template>

<style scoped>
.editor-toolbar {
  flex: none;
  display: flex;
  align-items: center;
  gap: 2px;
  padding: 6px 12px;
}
</style>
