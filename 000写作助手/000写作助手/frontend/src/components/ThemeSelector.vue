<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useThemeStore, type ThemeName } from '@/stores/theme'
import { useWorkspaceStore, DEFAULT_EDITOR_SETTINGS } from '@/stores/workspace'

const theme = useThemeStore()
const store = useWorkspaceStore()

const mode = computed({
  get: () => theme.theme,
  set: (v: string | number | boolean) => theme.setTheme(v as ThemeName),
})

/* ---------- 编辑器颜色设置（JSON，键名参考 VS Code） ---------- */
const showEditorSettings = ref(false)
const jsonText = ref('')

function openEditorSettings() {
  jsonText.value = JSON.stringify(store.editorSettings, null, 2)
  showEditorSettings.value = true
}

function applyEditorSettings() {
  try {
    const parsed = JSON.parse(jsonText.value)
    store.setEditorSettings(parsed)
    ElMessage.success('编辑器设置已应用并保存')
    showEditorSettings.value = false
  } catch (e) {
    ElMessage.error(`JSON 解析失败：${(e as Error).message}`)
  }
}

function resetEditorSettings() {
  store.setEditorSettings(DEFAULT_EDITOR_SETTINGS)
  jsonText.value = JSON.stringify(DEFAULT_EDITOR_SETTINGS, null, 2)
  ElMessage.success('已恢复默认设置')
}
</script>

<template>
  <div class="theme-selector">
    <el-segmented
      v-model="mode"
      size="small"
      :options="[
        { label: '浅色', value: 'light' },
        { label: '深色', value: 'dark' },
        { label: '高对比', value: 'hc' },
      ]"
    />
    <p class="theme-hint">主题选择会持久化到本地，下次打开自动恢复</p>

    <el-divider style="margin: 4px 0" />
    <el-button size="small" class="ed-btn" @click="openEditorSettings">编辑器颜色设置（JSON）</el-button>
    <p class="theme-hint">自定义编辑器文本/背景/行号/选区颜色与自动换行、Ctrl+滚轮缩放；键名与 VS Code 一致，默认取自你的 VS Code 调色板。留空颜色则继承主题。</p>

    <el-dialog v-model="showEditorSettings" title="编辑器颜色设置（JSON）" width="580px" :append-to-body="true">
      <el-input
        v-model="jsonText"
        type="textarea"
        :rows="20"
        class="json-editor"
        spellcheck="false"
      />
      <div class="json-hint">
        <div>支持的键：</div>
        <div>editor.foreground / editor.background / editorCursor.foreground</div>
        <div>editor.selectionBackground / editorLineNumber.foreground / editorLineNumber.activeForeground</div>
        <div>editor.wordWrap / editor.mouseWheelZoom / editor.fontSize</div>
        <div>tokenColors: heading, bold, italic, inlineCode, codeBlock, math, link, quote, listMarker, comment</div>
      </div>
      <template #footer>
        <el-button @click="resetEditorSettings">恢复默认</el-button>
        <el-button @click="showEditorSettings = false">取消</el-button>
        <el-button type="primary" @click="applyEditorSettings">保存并应用</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.theme-selector {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 16px;
}

.theme-hint {
  margin: 0;
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.6;
}

.ed-btn {
  width: 100%;
}

.json-editor :deep(.el-textarea__inner) {
  font-family: var(--editor-font);
  font-size: 12px;
  line-height: 1.6;
}

.json-hint {
  margin-top: 8px;
  font-size: 11px;
  color: var(--placeholder);
  line-height: 1.7;
  font-family: var(--editor-font);
}
</style>
