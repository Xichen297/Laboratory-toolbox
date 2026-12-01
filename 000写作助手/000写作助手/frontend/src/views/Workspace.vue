<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { ArrowDown, View, Close } from '@element-plus/icons-vue'
import { useWorkspaceStore } from '@/stores/workspace'
import { useThemeStore, type ThemeName } from '@/stores/theme'
import LeftSidebar from '@/components/LeftSidebar.vue'
import MarkdownEditor from '@/components/MarkdownEditor.vue'
import RightAssistant from '@/components/RightAssistant.vue'
import SaveDialog from '@/components/SaveDialog.vue'
import ExportWordDialog from '@/components/ExportWordDialog.vue'
import QuickOpenDialog from '@/components/QuickOpenDialog.vue'

const store = useWorkspaceStore()
const theme = useThemeStore()
const saveDialogRef = ref<InstanceType<typeof SaveDialog>>()
const exportWordRef = ref<InstanceType<typeof ExportWordDialog>>()
const quickOpenRef = ref<InstanceType<typeof QuickOpenDialog>>()

function onSave() {
  saveDialogRef.value?.open()
}

function onExportWord() {
  exportWordRef.value?.open()
}

function onQuickOpen() {
  quickOpenRef.value?.open()
}

function onThemeCommand(cmd: string) {
  theme.setTheme(cmd as ThemeName)
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && store.focusMode) {
    store.toggleFocusMode()
    return
  }
  if (e.altKey && e.code === 'KeyZ') {
    e.preventDefault()
    store.toggleEditorWordWrap()
    return
  }
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
    e.preventDefault()
    saveDialogRef.value?.saveToProject()
  } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'p') {
    e.preventDefault()
    onQuickOpen()
  }
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <div class="workspace">
    <header class="topbar" :class="{ 'focus-topbar': store.focusMode }">
      <div v-if="!store.focusMode" class="brand">
        AI Research Workspace
        <span class="brand-sub">@ xi_chen</span>
      </div>
      <div v-if="!store.focusMode" class="topbar-center">
        <el-input v-model="store.title" placeholder="论文名称" clearable class="title-input" />
      </div>
      <div v-else class="topbar-center focus-label">专注模式 — 按 Esc 或点击「退出专注」返回</div>
      <div class="topbar-actions">
        <el-button
          :type="store.focusMode ? 'warning' : 'default'"
          :icon="store.focusMode ? Close : View"
          title="专注模式（Esc 退出）：只显示编辑器"
          @click="store.toggleFocusMode()"
        >{{ store.focusMode ? '退出专注' : '专注' }}</el-button>
        <el-button type="primary" @click="onExportWord">导出 Word</el-button>
        <el-button @click="onSave">保存</el-button>
        <el-dropdown trigger="click" @command="onThemeCommand">
          <el-button>
            设置
            <el-icon class="el-icon--right"><ArrowDown /></el-icon>
          </el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="light" :class="{ 'theme-checked': theme.theme === 'light' }">浅色主题</el-dropdown-item>
              <el-dropdown-item command="dark" :class="{ 'theme-checked': theme.theme === 'dark' }">深色主题</el-dropdown-item>
              <el-dropdown-item command="hc" :class="{ 'theme-checked': theme.theme === 'hc' }">高对比主题</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </header>
    <main class="columns" :class="{ 'focus-columns': store.focusMode }">
      <LeftSidebar v-show="!store.focusMode" />
      <section class="col col-editor">
        <MarkdownEditor />
      </section>
      <RightAssistant v-show="!store.focusMode" />
    </main>
    <SaveDialog ref="saveDialogRef" />
    <ExportWordDialog ref="exportWordRef" />
    <QuickOpenDialog ref="quickOpenRef" />
  </div>
</template>

<style scoped>
.workspace {
  display: flex;
  flex-direction: column;
  height: 100vh;
  background: var(--bg-app);
}

.topbar {
  flex: none;
  height: 52px;
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 0 16px;
  background: var(--bg-topbar);
  border-bottom: 1px solid var(--border-color);
}

.brand {
  flex: none;
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  letter-spacing: 0.3px;
  white-space: nowrap;
}

.brand-sub {
  font-size: 12px;
  font-weight: 400;
  color: var(--text-secondary);
  margin-left: 6px;
}

.topbar-center {
  flex: 1;
  display: flex;
  justify-content: center;
}

.title-input {
  width: 100%;
  max-width: 480px;
}

.topbar-actions {
  flex: none;
  display: flex;
  align-items: center;
  gap: 8px;
}

.columns {
  flex: 1;
  display: flex;
  min-height: 0;
}

.col {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.col-editor {
  flex: 1;
}

.focus-label {
  text-align: center;
  font-size: 13px;
  color: var(--text-secondary);
}

.focus-topbar {
  border-bottom-color: var(--accent);
}
</style>
