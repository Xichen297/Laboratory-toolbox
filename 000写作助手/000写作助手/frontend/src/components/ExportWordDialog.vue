<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Document } from '@element-plus/icons-vue'
import { useProjectStore } from '@/stores/project'
import { useWorkspaceStore } from '@/stores/workspace'
import {
  getTemplateCandidates,
  getTemplateConfig,
  getWordExportProgress,
  openInSystem,
  startWordExport,
  type TemplateInfo,
} from '@/api/backend'

const project = useProjectStore()
const workspace = useWorkspaceStore()

const visible = ref(false)
const outputPath = ref('')
const templateFile = ref('')
const candidates = ref<string[]>([])
const templateInfo = ref<TemplateInfo | null>(null)
const exporting = ref(false)
const progress = ref(0)
const progressStep = ref('')
const done = ref(false)
const donePath = ref('')
const errorMsg = ref('')

let pollTimer: number | undefined

const outputName = computed(() => {
  try {
    return outputPath.value.split(/[\\/]/).pop() || ''
  } catch {
    return ''
  }
})

function defaultOutputPath(): string {
  const active = project.activeProject
  if (!active) return ''
  const title = (workspace.title || '论文').replace(/[\\/:*?"<>|]/g, '_').trim() || '论文'
  return `${active.path}\\output\\${title}.docx`
}

async function open() {
  const active = project.activeProject
  if (!active) {
    ElMessage.warning('请先在左侧「本地工程」打开论文工程')
    return
  }
  if (workspace.isDirty) {
    ElMessage.warning('当前文件有未保存修改，请先 Ctrl+S 保存后再导出')
    return
  }
  resetState()
  outputPath.value = defaultOutputPath()
  visible.value = true
  try {
    const { files } = await getTemplateCandidates(active.path)
    candidates.value = files
    if (files.length > 0) templateFile.value = files[0]
    await loadTemplateInfo()
  } catch {
    templateInfo.value = { status: 'missing', message: '无法读取模板候选列表' }
  }
}

async function loadTemplateInfo() {
  const active = project.activeProject
  if (!active) return
  try {
    templateInfo.value = await getTemplateConfig(active.path, templateFile.value || undefined)
  } catch (e) {
    templateInfo.value = { status: 'error', message: (e as Error).message }
  }
}

function resetState() {
  exporting.value = false
  progress.value = 0
  progressStep.value = ''
  done.value = false
  donePath.value = ''
  errorMsg.value = ''
  window.clearInterval(pollTimer)
}

watch(templateFile, () => {
  loadTemplateInfo()
})

async function startExport() {
  const active = project.activeProject
  if (!active || !active.currentFile) {
    ElMessage.warning('没有可导出的文件，请先打开一个 Markdown 文件')
    return
  }
  if (!outputPath.value.trim()) {
    ElMessage.warning('请填写输出位置')
    return
  }
  resetState()
  exporting.value = true
  try {
    const { job_id } = await startWordExport(
      active.path,
      active.currentFile,
      outputPath.value.trim(),
      templateFile.value || undefined,
    )
    pollTimer = window.setInterval(async () => {
      try {
        const st = await getWordExportProgress(job_id)
        progress.value = st.progress
        progressStep.value = st.step
        if (st.status === 'done') {
          window.clearInterval(pollTimer)
          exporting.value = false
          done.value = true
          donePath.value = st.output_path || ''
          ElMessage.success('Word 导出成功')
        } else if (st.status === 'error') {
          window.clearInterval(pollTimer)
          exporting.value = false
          errorMsg.value = st.error || '导出失败，请稍后重试'
        }
      } catch {
        window.clearInterval(pollTimer)
        exporting.value = false
        errorMsg.value = '导出任务状态查询失败，请重试'
      }
    }, 350)
  } catch (e) {
    exporting.value = false
    errorMsg.value = friendlyStartError((e as Error).message)
  }
}

function friendlyStartError(detail: string): string {
  if (detail.includes('422') || detail.includes('400')) {
    return '导出参数无效，请检查输出位置与模板文件'
  }
  return '无法开始导出任务，请确认后端服务已启动后重试'
}

async function onOpenFile() {
  try {
    await openInSystem(donePath.value)
  } catch (e) {
    ElMessage.error((e as Error).message)
  }
}

async function onOpenFolder() {
  try {
    await openInSystem(donePath.value, true)
  } catch (e) {
    ElMessage.error((e as Error).message)
  }
}

defineExpose({ open })
</script>

<template>
  <el-dialog
    v-model="visible"
    title="导出 Word"
    width="560px"
    :append-to-body="true"
    :close-on-click-modal="!exporting"
  >
    <!-- 配置阶段 -->
    <div v-if="!exporting && !done && !errorMsg" class="export-config">
      <div class="form-row">
        <div class="form-label">输出位置</div>
        <el-input v-model="outputPath" placeholder="D:\...\output\论文.docx" clearable>
          <template #prefix><el-icon><Document /></el-icon></template>
        </el-input>
      </div>
      <div class="form-row">
        <div class="form-label">模板</div>
        <el-select
          v-model="templateFile"
          placeholder="自动识别工程内模板要求 JSON"
          clearable
          class="template-select"
        >
          <el-option v-for="f in candidates" :key="f" :label="f" :value="f" />
        </el-select>
      </div>

      <div class="template-status">
        <template v-if="templateInfo?.status === 'ok'">
          <el-tag type="success" size="small">模板已读取</el-tag>
          <span class="template-file">{{ templateInfo.file }}</span>
          <span v-if="templateInfo.config?.template_file" class="template-src">
            （{{ templateInfo.config.template_file }}）
          </span>
          <div v-if="templateInfo.warnings?.length" class="template-warn">
            <div v-for="(w, i) in templateInfo.warnings" :key="i">· {{ w }}</div>
          </div>
        </template>
        <template v-else-if="templateInfo?.status === 'missing'">
          <el-tag type="warning" size="small">未找到模板</el-tag>
          <span class="template-file">{{ templateInfo.message }}</span>
        </template>
        <template v-else-if="templateInfo?.status === 'error'">
          <el-tag type="danger" size="small">模板错误</el-tag>
          <span class="template-file">{{ templateInfo.message }}</span>
        </template>
      </div>

      <div class="export-note">
        将导出当前文件「{{ project.activeProject?.currentFile }}」为 .docx，保留标题层级、正文、
        加粗/斜体、表格、图片与 LaTeX 公式（公式转 Word 原生公式）。图片按原文件插入，不做修改。
      </div>
    </div>

    <!-- 进度阶段 -->
    <div v-else-if="exporting" class="export-progress">
      <el-progress :percentage="progress" :stroke-width="10" />
      <div class="progress-step">{{ progressStep || '正在准备…' }}</div>
    </div>

    <!-- 成功阶段 -->
    <div v-else-if="done" class="export-done">
      <div class="done-icon">✓</div>
      <div class="done-title">导出成功</div>
      <div class="done-file">{{ outputName }}</div>
      <div class="done-path" :title="donePath">{{ donePath }}</div>
    </div>

    <!-- 失败阶段 -->
    <div v-else class="export-error">
      <el-alert :title="errorMsg" type="error" :closable="false" show-icon />
    </div>

    <template #footer>
      <template v-if="!exporting && !done && !errorMsg">
        <el-button @click="visible = false">取消</el-button>
        <el-button type="primary" @click="startExport">开始导出</el-button>
      </template>
      <template v-else-if="done">
        <el-button @click="onOpenFolder">打开所在文件夹</el-button>
        <el-button type="primary" @click="onOpenFile">打开文件</el-button>
      </template>
      <template v-else-if="errorMsg">
        <el-button @click="resetState">返回</el-button>
        <el-button type="primary" @click="startExport">重试</el-button>
      </template>
      <template v-else>
        <el-button disabled>导出中…</el-button>
      </template>
    </template>
  </el-dialog>
</template>

<style scoped>
.export-config {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.form-row {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
}

.template-select {
  width: 100%;
}

.template-status {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 12px;
  color: var(--text-secondary);
}

.template-file {
  font-family: var(--editor-font);
}

.template-src {
  color: var(--placeholder);
}

.template-warn {
  width: 100%;
  color: #e6a23c;
  font-size: 11px;
  line-height: 1.6;
}

.export-note {
  font-size: 12px;
  color: var(--placeholder);
  line-height: 1.7;
  border-top: 1px solid var(--border-color);
  padding-top: 10px;
}

.export-progress {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 12px 4px;
}

.progress-step {
  font-size: 12px;
  color: var(--text-secondary);
  text-align: center;
}

.export-done {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 12px 0;
}

.done-icon {
  font-size: 34px;
  color: #67c23a;
  font-weight: 700;
}

.done-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
}

.done-file {
  font-size: 13px;
  color: var(--text-primary);
  font-weight: 600;
}

.done-path {
  font-size: 11px;
  color: var(--placeholder);
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: var(--editor-font);
}

.export-error {
  padding: 4px 0;
}
</style>
