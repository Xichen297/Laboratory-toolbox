<script setup lang="ts">
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useProjectStore } from '@/stores/project'
import { useWorkspaceStore } from '@/stores/workspace'
import { saveProjectFile, exportZipUrl } from '@/api/backend'

const project = useProjectStore()
const workspace = useWorkspaceStore()

const visible = ref(false)
const saving = ref(false)

function open() {
  visible.value = true
}

/** 保存到当前激活工程目录（Ctrl+S / 保存按钮共用） */
async function saveToProject() {
  const active = project.activeProject
  if (!active) {
    open()
    return
  }
  const filename = active.currentFile || 'paper.md'
  saving.value = true
  try {
    await saveProjectFile(active.path, filename, workspace.content)
    workspace.markSaved()
    ElMessage.success('Project saved successfully')
    visible.value = false
  } catch (e) {
    ElMessage.error(`保存失败：${(e as Error).message}`)
  } finally {
    saving.value = false
  }
}

function onExportZip() {
  const active = project.activeProject
  if (!active) return
  window.open(exportZipUrl(active.path), '_blank')
  visible.value = false
}

function onExportMd() {
  const blob = new Blob([workspace.content], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${workspace.title || 'paper'}.md`
  a.click()
  URL.revokeObjectURL(url)
  visible.value = false
  ElMessage.success('已导出 Markdown 文件')
}

defineExpose({ open, saveToProject })
</script>

<template>
  <el-dialog v-model="visible" title="保存 / 导出" width="560px" :append-to-body="true">
    <div class="save-options">
      <button
        class="save-option"
        :disabled="!project.activeProject || saving"
        @click="saveToProject"
      >
        <div class="save-option-title">保存到工程目录</div>
        <div class="save-option-desc">
          {{ project.activeProject ? `写入 ${project.activeProject.currentFile || 'paper.md'}` : '请先在左侧「本地工程」打开目录' }}
        </div>
      </button>
      <button class="save-option" :disabled="!project.activeProject" @click="onExportZip">
        <div class="save-option-title">导出 ZIP 工程包</div>
        <div class="save-option-desc">
          {{ project.activeProject ? '打包整个工程为 paper_project.zip' : '请先在左侧「本地工程」打开目录' }}
        </div>
      </button>
      <button class="save-option" @click="onExportMd">
        <div class="save-option-title">导出 Markdown</div>
        <div class="save-option-desc">将当前编辑器内容下载为 .md 文件</div>
      </button>
    </div>
    <template #footer>
      <el-button :disabled="saving" @click="visible = false">关闭</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.save-options {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.save-option {
  display: block;
  width: 100%;
  text-align: left;
  padding: 12px 14px;
  border: 1px solid var(--border-color);
  border-radius: 6px;
  background: transparent;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}

.save-option:hover:not(:disabled) {
  border-color: var(--accent);
  background: var(--bg-hover);
}

.save-option:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.save-option-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.save-option-desc {
  margin-top: 3px;
  font-size: 12px;
  color: var(--text-secondary);
}
</style>
