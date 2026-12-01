<script setup lang="ts">
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useProjectStore } from '@/stores/project'
import { useWorkspaceStore } from '@/stores/workspace'
import { initProjectTemplate } from '@/api/backend'
import { paperTemplates, type PaperTemplate } from '@/data/templates'

const visible = defineModel<boolean>({ default: false })

const project = useProjectStore()
const workspace = useWorkspaceStore()
const applying = ref(false)

async function apply(t: PaperTemplate) {
  const active = project.activeProject
  applying.value = true
  try {
    if (active) {
      await initProjectTemplate(active.path, t.filename, t.content)
      const content = await project.loadFile(active.path, t.filename)
      workspace.setContent(content)
      workspace.setCaretIndex(0)
      ElMessage.success(`模板已应用：${t.filename}（含 sections/ 与 figure/ 骨架）`)
    } else {
      workspace.setContent(t.content)
      workspace.setCaretIndex(0)
      ElMessage.success('模板已载入编辑器（尚未打开工程，不会写入磁盘）')
    }
    visible.value = false
  } catch (e) {
    ElMessage.error(`应用失败：${(e as Error).message}`)
  } finally {
    applying.value = false
  }
}
</script>

<template>
  <el-dialog
    v-model="visible"
    title="插入论文模板"
    width="620px"
    :append-to-body="true"
  >
    <div class="template-list">
      <div
        v-for="t in paperTemplates"
        :key="t.id"
        class="template-card"
        @click="apply(t)"
      >
        <div class="template-label">{{ t.label }}</div>
        <div class="template-file">{{ t.filename }}</div>
        <div class="template-desc">{{ t.description }}</div>
      </div>
    </div>
    <template #footer>
      <span class="template-foot-hint">已打开工程时，模板将写入工程目录并创建 sections/、figure/ 骨架</span>
      <el-button :loading="applying" @click="visible = false">取消</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.template-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.template-card {
  padding: 12px 14px;
  border: 1px solid var(--border-color);
  border-radius: 6px;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}

.template-card:hover {
  border-color: var(--accent);
  background: var(--bg-hover);
}

.template-label {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.template-file {
  margin-top: 2px;
  font-size: 12px;
  font-family: var(--editor-font);
  color: var(--accent);
}

.template-desc {
  margin-top: 4px;
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.6;
}

.template-foot-hint {
  margin-right: 12px;
  font-size: 12px;
  color: var(--text-secondary);
}
</style>
