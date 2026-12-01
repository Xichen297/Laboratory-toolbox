<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { FolderOpened, ArrowRight, Close, Refresh, Search, FolderAdd, DocumentAdd, Pointer, Delete, EditPen, Document } from '@element-plus/icons-vue'
import { useProjectStore, type OpenedProject } from '@/stores/project'
import { useWorkspaceStore } from '@/stores/workspace'
import {
  createProjectEntry,
  deleteProjectEntry,
  getTemplateConfig,
  openInSystem,
  renameProjectEntry,
  type ProjectFile,
  type TemplateInfo,
} from '@/api/backend'
import TemplateSelector from '@/components/TemplateSelector.vue'
import DirBrowser from '@/components/DirBrowser.vue'
import FileTreeNode, { type FileNode } from '@/components/FileTreeNode.vue'

const project = useProjectStore()
const workspace = useWorkspaceStore()

const pathInput = ref('')
const opening = ref(false)
const expandedPaths = ref<Set<string>>(new Set())
const showTemplateDialog = ref(false)
const showDirBrowser = ref(false)
const search = ref('')
const expandedDirs = ref<Set<string>>(new Set())

/* ---------- 右键菜单（VS Code 风格：新建/重命名/删除/在资源管理器中显示） ---------- */
interface CtxState {
  visible: boolean
  x: number
  y: number
  proj: OpenedProject | null
  node: FileNode | null
}
const ctx = ref<CtxState>({ visible: false, x: 0, y: 0, proj: null, node: null })

function onNodeContext(proj: OpenedProject, node: FileNode, e: MouseEvent) {
  e.preventDefault()
  ctx.value = { visible: true, x: e.clientX, y: e.clientY, proj, node }
}

function onBlankContext(proj: OpenedProject, e: MouseEvent) {
  if ((e.target as HTMLElement).closest('.tree-row')) return
  e.preventDefault()
  ctx.value = { visible: true, x: e.clientX, y: e.clientY, proj, node: null }
}

function closeCtx() {
  ctx.value.visible = false
}

onMounted(() => document.addEventListener('click', closeCtx))
onBeforeUnmount(() => document.removeEventListener('click', closeCtx))

function parentDirOf(node: FileNode | null): string {
  if (!node) return ''
  if (node.is_dir) return node.path + '/'
  return node.path.includes('/') ? node.path.slice(0, node.path.lastIndexOf('/') + 1) : ''
}

/** 相对路径 -> 绝对路径（资源管理器定位用） */
function absPath(projPath: string, relPath: string): string {
  return `${projPath}\\${relPath.replace(/\//g, '\\')}`
}

/** 操作后同步当前文件（重命名/删除/移动） */
function fixCurrentAfterOp(proj: OpenedProject, oldPath: string, newPath?: string) {
  const cf = proj.currentFile
  if (!cf) return
  if (cf === oldPath) proj.currentFile = newPath ?? ''
  else if (cf.startsWith(oldPath + '/')) {
    proj.currentFile = newPath ? newPath + cf.slice(oldPath.length) : ''
  }
}

async function refreshTree(proj: OpenedProject) {
  await project.refreshProject(proj.path)
}

async function actOpen() {
  const { proj, node } = ctx.value
  closeCtx()
  if (proj && node) onOpenFile(proj, node)
}

async function actNewFile() {
  const { proj, node } = ctx.value
  closeCtx()
  if (!proj) return
  const dir = node ? parentDirOf(node) : ''
  try {
    const { value } = await ElMessageBox.prompt('文件名（可含子路径，如 sections/intro.md）', '新建文件', {
      inputValue: dir + '新建文件.md',
      confirmButtonText: '创建',
      cancelButtonText: '取消',
    })
    const name = (value || '').trim().replace(/\\/g, '/')
    if (!name) return
    await createProjectEntry(proj.path, name, false)
    await refreshTree(proj)
    if (name.includes('/')) expandedDirs.value.add(name.slice(0, name.lastIndexOf('/')))
    ElMessage.success(`已创建 ${name}`)
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') ElMessage.error(`创建失败：${(e as Error).message}`)
  }
}

async function actNewFolder() {
  const { proj, node } = ctx.value
  closeCtx()
  if (!proj) return
  const dir = node ? parentDirOf(node) : ''
  try {
    const { value } = await ElMessageBox.prompt('文件夹名（可含子路径）', '新建文件夹', {
      inputValue: dir + '新建文件夹',
      confirmButtonText: '创建',
      cancelButtonText: '取消',
    })
    const name = (value || '').trim().replace(/\\/g, '/')
    if (!name) return
    await createProjectEntry(proj.path, name, true)
    await refreshTree(proj)
    expandedDirs.value.add(name)
    ElMessage.success(`已创建文件夹 ${name}`)
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') ElMessage.error(`创建失败：${(e as Error).message}`)
  }
}

async function actRename() {
  const { proj, node } = ctx.value
  closeCtx()
  if (!proj || !node) return
  try {
    const { value } = await ElMessageBox.prompt('新路径（改名或移动；含子路径即移动位置）', `重命名：${node.name}`, {
      inputValue: node.path,
      confirmButtonText: '确定',
      cancelButtonText: '取消',
    })
    const newPath = (value || '').trim().replace(/\\/g, '/')
    if (!newPath || newPath === node.path) return
    await renameProjectEntry(proj.path, node.path, newPath)
    fixCurrentAfterOp(proj, node.path, newPath)
    await refreshTree(proj)
    ElMessage.success(`已重命名为 ${newPath}`)
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') ElMessage.error(`重命名失败：${(e as Error).message}`)
  }
}

async function actDelete() {
  const { proj, node } = ctx.value
  closeCtx()
  if (!proj || !node) return
  try {
    await ElMessageBox.confirm(
      node.is_dir ? `删除文件夹「${node.path}」及其全部内容？（不可恢复）` : `删除文件「${node.path}」？（不可恢复）`,
      '删除',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
    await deleteProjectEntry(proj.path, node.path)
    fixCurrentAfterOp(proj, node.path)
    await refreshTree(proj)
    ElMessage.success('已删除')
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') ElMessage.error(`删除失败：${(e as Error).message}`)
  }
}

async function actReveal() {
  const { proj, node } = ctx.value
  closeCtx()
  if (!proj || !node) return
  try {
    await openInSystem(absPath(proj.path, node.path), true)
  } catch (e) {
    ElMessage.error((e as Error).message)
  }
}
const templateInfo = ref<TemplateInfo | null>(null)
const templateExpanded = ref(false)

const CLICKABLE = /\.(md|markdown|tex|txt|bib)$/i

/* ---------- 工程文件树：由扁平文件列表构建，支持文件夹折叠 ---------- */

function buildTree(files: ProjectFile[]): FileNode[] {
  const root: FileNode = { name: '', path: '', is_dir: true, size: 0, children: [] }
  const index = new Map<string, FileNode>([['', root]])
  const sorted = [...files].sort(
    (a, b) => a.path.split('/').length - b.path.split('/').length || a.path.localeCompare(b.path),
  )
  for (const f of sorted) {
    const parts = f.path.split('/')
    const name = parts[parts.length - 1]
    const parentPath = parts.slice(0, -1).join('/')
    const parent = index.get(parentPath) ?? root
    const node: FileNode = { name, path: f.path, is_dir: f.is_dir, size: f.size, children: [] }
    parent.children.push(node)
    if (f.is_dir) index.set(f.path, node)
  }
  const sortRec = (nodes: FileNode[]) => {
    nodes.sort(
      (a, b) => Number(b.is_dir) - Number(a.is_dir) || a.name.localeCompare(b.name, 'zh-CN'),
    )
    nodes.forEach((n) => sortRec(n.children))
  }
  sortRec(root.children)
  return root.children
}

/** 搜索时保留匹配节点及其祖先路径；返回 (树, 是否处于搜索态) */
function filterTree(nodes: FileNode[], kw: string): FileNode[] {
  const out: FileNode[] = []
  for (const n of nodes) {
    if (n.is_dir) {
      const children = filterTree(n.children, kw)
      if (children.length > 0 || n.name.toLowerCase().includes(kw)) {
        out.push({ ...n, children })
      }
    } else if (n.name.toLowerCase().includes(kw)) {
      out.push(n)
    }
  }
  return out
}

function treeOf(proj: OpenedProject): FileNode[] {
  const kw = search.value.trim().toLowerCase()
  const tree = buildTree(proj.files)
  if (!kw) return tree
  return filterTree(tree, kw)
}

function toggleDir(dirPath: string) {
  const next = new Set(expandedDirs.value)
  if (next.has(dirPath)) next.delete(dirPath)
  else next.add(dirPath)
  expandedDirs.value = next
}

/** 展开某工程的第一层目录（打开工程时的默认状态） */
function expandTopLevel(proj: OpenedProject) {
  for (const f of proj.files) {
    if (f.is_dir && !f.path.includes('/')) {
      expandedDirs.value.add(f.path)
    }
  }
}

async function loadTemplateInfo() {
  try {
    templateInfo.value = await getTemplateConfig(project.activePath)
  } catch {
    templateInfo.value = null
  }
}

async function onRefresh() {
  const active = project.activeProject
  if (!active) return
  try {
    await project.refreshProject(active.path)
    await loadTemplateInfo()
    ElMessage.success('工程文件已刷新')
  } catch (e) {
    ElMessage.error(`刷新失败：${(e as Error).message}`)
  }
}

function toggleExpand(path: string) {
  const next = new Set(expandedPaths.value)
  if (next.has(path)) next.delete(path)
  else next.add(path)
  expandedPaths.value = next
}

function isExpanded(path: string) {
  return expandedPaths.value.has(path)
}

async function openDir(path: string) {
  opening.value = true
  try {
    const info = await project.addProject(path)
    expandedPaths.value.add(info.path)
    const opened = project.projects.find((p) => p.path === info.path)
    if (opened) expandTopLevel(opened)
    workspace.setTitle(info.name)
    if (info.content) {
      workspace.setContent(info.content)
      workspace.setCaretIndex(0)
    }
    workspace.markSaved()
    loadTemplateInfo()
    ElMessage.success(`已打开工程：${info.name}`)
  } catch (e) {
    ElMessage.error(`打开失败：${(e as Error).message}`)
  } finally {
    opening.value = false
  }
}

function onOpenInput() {
  const p = pathInput.value.trim()
  if (!p) {
    ElMessage.warning('请输入工程目录路径')
    return
  }
  openDir(p)
}

function onDirSelected(path: string) {
  openDir(path)
}

function onSelectProject(p: OpenedProject) {
  project.setActive(p.path)
  expandedPaths.value.add(p.path)
  expandTopLevel(p)
  workspace.setTitle(p.name)
  if (p.currentFile) {
    loadFile(p.path, p.currentFile)
  }
}

async function loadFile(path: string, filename: string) {
  try {
    const content = await project.loadFile(path, filename)
    workspace.setContent(content)
    workspace.setCaretIndex(0)
    workspace.markSaved()
  } catch (e) {
    ElMessage.error(`加载失败：${(e as Error).message}`)
  }
}

function onOpenFile(proj: OpenedProject, f: ProjectFile) {
  if (f.is_dir) {
    ElMessage.info('目录：请直接编辑其中的文件')
    return
  }
  if (!CLICKABLE.test(f.path)) {
    ElMessage.info('该文件类型暂不支持编辑，可保存工程后手动处理')
    return
  }
  loadFile(proj.path, f.path)
}

async function onRemove(proj: OpenedProject) {
  try {
    await ElMessageBox.confirm(
      `从列表中移除工程「${proj.name}」？（不会删除磁盘上的任何文件）`,
      '移除工程',
      { type: 'warning', confirmButtonText: '移除', cancelButtonText: '取消' },
    )
    project.removeProject(proj.path)
    ElMessage.success('已移除工程')
  } catch {
    // 用户取消
  }
}

onMounted(async () => {
  await project.restore()
  const active = project.activeProject
  if (active) {
    expandedPaths.value.add(active.path)
    expandTopLevel(active)
    workspace.setTitle(active.name)
    if (active.currentFile) {
      loadFile(active.path, active.currentFile)
    } else {
      workspace.markSaved()
    }
    loadTemplateInfo()
  }
  if (project.missingPaths.length > 0) {
    ElMessage.warning('上次打开的部分工程已不存在，请重新选择工程文件夹')
  }
})
</script>

<template>
  <div class="project-manager">
    <div class="pm-open-row">
      <el-input
        v-model="pathInput"
        size="small"
        placeholder="工程目录路径，如 D:/papers/my_paper"
        clearable
        @keyup.enter="onOpenInput"
      />
      <el-button size="small" type="primary" :loading="opening" @click="onOpenInput">打开</el-button>
      <el-button size="small" @click="showDirBrowser = true">浏览…</el-button>
    </div>

    <div v-if="project.missingPaths.length > 0" class="pm-missing">
      <span>上次打开的工程已不存在，请重新选择工程文件夹。</span>
    </div>

    <div v-if="project.projects.length > 0" class="pm-tools">
      <el-input
        v-model="search"
        size="small"
        placeholder="搜索工程文件…"
        clearable
        class="pm-search"
        :prefix-icon="Search"
      />
      <el-button size="small" :icon="Refresh" title="刷新工程文件" @click="onRefresh" />
    </div>

    <div v-if="templateInfo" class="pm-template" :class="templateInfo.status" @click="templateExpanded = !templateExpanded">
      <div class="pm-template-head">
        <span class="pm-template-tag" :class="templateInfo.status">
          {{ templateInfo.status === 'ok' ? '模板' : templateInfo.status === 'missing' ? '无模板' : '模板错误' }}
        </span>
        <span class="pm-template-file" :title="templateInfo.file">
          {{ templateInfo.file || '未找到模板要求 JSON' }}
        </span>
      </div>
      <div v-if="templateInfo.status === 'error' && templateInfo.message" class="pm-template-msg error">
        {{ templateInfo.message }}
      </div>
      <div v-else-if="templateExpanded && templateInfo.warnings?.length" class="pm-template-msg warn">
        <div v-for="(w, i) in templateInfo.warnings" :key="i">· {{ w }}</div>
      </div>
    </div>

    <div v-if="project.projects.length > 0" class="pm-list">
      <div
        v-for="proj in project.projects"
        :key="proj.path"
        class="pm-project"
        :class="{ active: project.activePath === proj.path }"
      >
        <div class="pm-project-head" @click="onSelectProject(proj)">
          <el-icon class="pm-arrow" :class="{ open: isExpanded(proj.path) }" @click.stop="toggleExpand(proj.path)">
            <ArrowRight />
          </el-icon>
          <el-icon class="pm-folder"><FolderOpened /></el-icon>
          <span class="pm-name" :title="proj.path">{{ proj.name }}</span>
          <el-icon class="pm-remove" title="从列表移除" @click.stop="onRemove(proj)"><Close /></el-icon>
        </div>
        <div v-if="isExpanded(proj.path)" class="pm-files" @contextmenu.prevent="onBlankContext(proj, $event)">
          <div class="pm-current">当前文件：{{ proj.currentFile || '—' }}</div>
          <FileTreeNode
            v-for="node in treeOf(proj)"
            :key="node.path"
            :node="node"
            :expanded="expandedDirs"
            :current-file="proj.currentFile"
            :depth="0"
            :force-open="!!search.trim()"
            @toggle="toggleDir"
            @open="(n) => onOpenFile(proj, n)"
            @context="(n, ev) => onNodeContext(proj, n, ev)"
          />
          <div v-if="proj.files.length === 0" class="pm-empty">目录为空，可点击"插入模板"生成骨架</div>
        </div>
      </div>
      <div class="pm-actions">
        <el-button size="small" plain @click="showTemplateDialog = true">插入模板</el-button>
      </div>
    </div>

    <div v-else class="pm-empty pm-empty-main">
      <el-icon class="pm-empty-icon"><FolderOpened /></el-icon>
      <p>尚未打开工程。输入目录路径或点击"浏览…"选择，可同时打开多个工程。</p>
      <p class="pm-hint">文件将保存在你的本地目录中，而不是浏览器缓存。</p>
    </div>

    <TemplateSelector v-model="showTemplateDialog" />
    <DirBrowser v-model="showDirBrowser" @select="onDirSelected" />

    <div v-if="ctx.visible" class="ctx-menu" :style="{ left: ctx.x + 'px', top: ctx.y + 'px' }">
      <template v-if="ctx.node && !ctx.node.is_dir">
        <button class="ctx-item" @click="actOpen">
          <el-icon><Document /></el-icon><span>打开</span>
        </button>
      </template>
      <template v-if="!ctx.node || ctx.node.is_dir">
        <button class="ctx-item" @click="actNewFile">
          <el-icon><DocumentAdd /></el-icon><span>新建文件</span>
        </button>
        <button class="ctx-item" @click="actNewFolder">
          <el-icon><FolderAdd /></el-icon><span>新建文件夹</span>
        </button>
        <div class="ctx-sep"></div>
      </template>
      <template v-if="ctx.node">
        <button class="ctx-item" @click="actRename">
          <el-icon><EditPen /></el-icon><span>重命名 / 移动</span>
        </button>
        <button class="ctx-item ctx-danger" @click="actDelete">
          <el-icon><Delete /></el-icon><span>删除</span>
        </button>
        <div class="ctx-sep"></div>
        <button class="ctx-item" @click="actReveal">
          <el-icon><Pointer /></el-icon><span>在资源管理器中显示</span>
        </button>
      </template>
      <template v-if="!ctx.node">
        <button class="ctx-item" @click="closeCtx(); onRefresh()">
          <el-icon><Refresh /></el-icon><span>刷新</span>
        </button>
      </template>
    </div>
  </div>
</template>

<style scoped>
.project-manager {
  height: 100%;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 14px;
}

.pm-open-row {
  flex: none;
  display: flex;
  gap: 6px;
}

.pm-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.pm-project {
  border: 1px solid var(--border-color);
  border-radius: 6px;
  overflow: hidden;
}

.pm-project.active {
  border-color: var(--accent);
}

.pm-project-head {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 10px;
  cursor: pointer;
  background: var(--bg-quote);
  transition: background 0.15s;
}

.pm-project-head:hover {
  background: var(--bg-hover);
}

.pm-arrow {
  flex: none;
  font-size: 12px;
  color: var(--text-secondary);
  transition: transform 0.15s;
}

.pm-arrow.open {
  transform: rotate(90deg);
}

.pm-folder {
  flex: none;
  color: var(--accent);
}

.pm-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
}

.pm-remove {
  flex: none;
  color: var(--text-secondary);
  cursor: pointer;
  border-radius: 4px;
  padding: 2px;
  transition: color 0.15s, background 0.15s;
}

.pm-remove:hover {
  color: #f56c6c;
  background: var(--bg-hover);
}

.pm-files {
  border-top: 1px solid var(--border-color);
  display: flex;
  flex-direction: column;
  padding: 4px 0 6px;
}

.pm-current {
  padding: 5px 12px;
  font-size: 11px;
  color: var(--placeholder);
}

.pm-file {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 5px 12px;
  font-size: 12px;
  color: var(--text-secondary);
  cursor: pointer;
  transition: background 0.15s, color 0.15s;
}

.pm-file:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.pm-file.current {
  color: var(--accent);
  background: rgba(74, 158, 255, 0.1);
}

.pm-file-icon {
  flex: none;
  color: var(--text-secondary);
}

.pm-file-icon.dir {
  color: var(--accent);
}

.pm-file-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: var(--editor-font);
}

.pm-file-size {
  flex: none;
  font-size: 11px;
  color: var(--placeholder);
}

.pm-actions {
  display: flex;
  justify-content: flex-end;
  padding-top: 4px;
}

.pm-empty {
  text-align: center;
  color: var(--text-secondary);
  font-size: 12px;
  padding: 14px 0;
  line-height: 1.6;
}

.pm-empty-main {
  padding-top: 24px;
}

.pm-empty-icon {
  font-size: 32px;
  color: var(--placeholder);
}

.pm-hint {
  color: var(--placeholder);
  font-size: 11px;
}

.pm-missing {
  flex: none;
  padding: 8px 10px;
  border: 1px solid #e6a23c;
  border-radius: 6px;
  background: rgba(230, 162, 60, 0.08);
  color: #e6a23c;
  font-size: 12px;
  line-height: 1.5;
}

.pm-tools {
  flex: none;
  display: flex;
  gap: 6px;
}

.pm-search {
  flex: 1;
}

.pm-template {
  flex: none;
  border: 1px solid var(--border-color);
  border-radius: 6px;
  padding: 8px 10px;
  cursor: pointer;
  transition: border-color 0.15s;
}

.pm-template:hover {
  border-color: var(--accent);
}

.pm-template.error {
  border-color: #f56c6c;
}

.pm-template-head {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.pm-template-tag {
  flex: none;
  font-size: 11px;
  padding: 1px 8px;
  border-radius: 4px;
  background: rgba(103, 194, 58, 0.12);
  color: #67c23a;
}

.pm-template-tag.missing {
  background: rgba(230, 162, 60, 0.12);
  color: #e6a23c;
}

.pm-template-tag.error {
  background: rgba(245, 108, 108, 0.12);
  color: #f56c6c;
}

.pm-template-file {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  color: var(--text-secondary);
  font-family: var(--editor-font);
}

.pm-template-msg {
  margin-top: 6px;
  font-size: 11px;
  line-height: 1.6;
}

.pm-template-msg.error {
  color: #f56c6c;
}

.pm-template-msg.warn {
  color: #e6a23c;
}

.ctx-menu {
  position: fixed;
  z-index: 3000;
  min-width: 180px;
  padding: 4px;
  background: var(--bg-panel);
  border: 1px solid var(--border-color);
  border-radius: 6px;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.2);
}

.ctx-item {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border: none;
  border-radius: 4px;
  background: transparent;
  color: var(--text-primary);
  font-size: 12px;
  cursor: pointer;
  text-align: left;
}

.ctx-item:hover {
  background: var(--bg-hover);
}

.ctx-item.ctx-danger {
  color: #f56c6c;
}

.ctx-sep {
  height: 1px;
  margin: 3px 6px;
  background: var(--border-color);
}
</style>
