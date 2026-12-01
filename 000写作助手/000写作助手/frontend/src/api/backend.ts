// AI Paper Workspace FastAPI 后端地址，根目录 .env 中 VITE_BACKEND_API 可覆盖
export const API_BASE = import.meta.env.VITE_BACKEND_API || '/paperapi'

export interface ProjectFile {
  path: string
  is_dir: boolean
  size: number
}

export interface ProjectInfo {
  name: string
  path: string
  files: ProjectFile[]
  default_file: string | null
  content: string
}

const BACKEND_NOT_RUNNING = '无法连接后端服务，请先运行项目根目录的 启动服务.bat 启动后端'

/** 统一处理非 2xx 响应：后端 HTTPException 返回 JSON detail；
 *  响应体不是 JSON（如 Vite 代理报错）说明后端未启动或网络异常 */
async function ensureOk(res: Response, endpoint: string): Promise<void> {
  if (res.ok) return
  try {
    const data = await res.json()
    if (data && typeof data.detail === 'string' && data.detail) {
      throw new Error(data.detail)
    }
  } catch (e) {
    if (e instanceof Error && !(e instanceof SyntaxError) && e.message && !e.message.includes('Unexpected token')) {
      throw e
    }
  }
  if (res.status >= 500) {
    throw new Error(BACKEND_NOT_RUNNING)
  }
  throw new Error(`接口 ${endpoint} 返回 ${res.status}`)
}

async function post<T>(url: string, body: unknown): Promise<T> {
  const res = await fetch(`${API_BASE}${url}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  await ensureOk(res, url)
  return res.json()
}

export async function openProject(path: string): Promise<ProjectInfo> {
  return post<ProjectInfo>('/project/open', { path })
}

export async function readProjectFile(
  path: string,
  filename: string,
): Promise<{ filename: string; content: string }> {
  const res = await fetch(
    `${API_BASE}/project/read?path=${encodeURIComponent(path)}&filename=${encodeURIComponent(filename)}`,
  )
  await ensureOk(res, '/project/read')
  return res.json()
}

export async function saveProjectFile(path: string, filename: string, content: string) {
  return post<{ status: string; message: string }>('/project/save', { path, filename, content })
}

export async function initProjectTemplate(path: string, filename: string, content: string) {
  return post<{ status: string; message: string; default_file: string }>('/project/init-template', {
    path,
    filename,
    content,
  })
}

/** ZIP 打包下载地址（浏览器打开即触发下载） */
export function exportZipUrl(path: string): string {
  return `${API_BASE}/project/export-zip?path=${encodeURIComponent(path)}`
}


/* ---------- 增量功能：模板 JSON / Word 导出 / 系统打开 ---------- */

export interface TemplateStyle {
  font_cn?: string
  font_western?: string
  size_pt?: number
  size_name?: string
  bold?: boolean
  align?: string
  line_spacing?: number
  space_before_lines?: number
  space_after_lines?: number
  first_line_indent_chars?: number
  usage?: string
}

export interface TemplateConfig {
  template_file?: string
  scope?: string
  page?: { margins_cm?: Record<string, number> }
  styles?: Record<string, TemplateStyle>
}

export interface TemplateInfo {
  status: 'ok' | 'missing' | 'error'
  file?: string
  candidates?: string[]
  config?: TemplateConfig
  warnings?: string[]
  message?: string
  errors?: string[]
}

/** 解析工程内模板要求 JSON（不指定文件名时自动识别） */
export async function getTemplateConfig(path: string, filename?: string): Promise<TemplateInfo> {
  const q = new URLSearchParams({ path })
  if (filename) q.set('filename', filename)
  const res = await fetch(`${API_BASE}/project/template-config?${q.toString()}`)
  await ensureOk(res, '/project/template-config')
  return res.json()
}

export async function getTemplateCandidates(path: string): Promise<{ files: string[] }> {
  const res = await fetch(`${API_BASE}/project/template-candidates?path=${encodeURIComponent(path)}`)
  await ensureOk(res, '/project/template-candidates')
  return res.json()
}

export interface ExportWordStartResult {
  job_id: string
}

/** 启动 Markdown -> Word 导出后台任务 */
export async function startWordExport(
  projectPath: string,
  filename: string,
  outputPath: string,
  templateFilename?: string,
): Promise<ExportWordStartResult> {
  const res = await fetch(`${API_BASE}/export/word/start`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      project_path: projectPath,
      filename,
      output_path: outputPath,
      template_filename: templateFilename || null,
    }),
  })
  if (!res.ok) throw new Error(`接口 /export/word/start 返回 ${res.status}`)
  return res.json()
}

export interface ExportWordProgress {
  status: 'running' | 'done' | 'error'
  progress: number
  step: string
  output_path: string | null
  error: string | null
}

export async function getWordExportProgress(jobId: string): Promise<ExportWordProgress> {
  const res = await fetch(`${API_BASE}/export/word/progress/${encodeURIComponent(jobId)}`)
  await ensureOk(res, '/export/word/progress')
  return res.json()
}

/** 用系统默认程序打开文件；reveal=true 时在资源管理器中定位 */
export async function openInSystem(path: string, reveal = false): Promise<void> {
  const q = new URLSearchParams({ path })
  if (reveal) q.set('reveal', 'true')
  const res = await fetch(`${API_BASE}/system/open?${q.toString()}`)
  await ensureOk(res, '/system/open')
  return
}

/** 弹出 Windows 原生文件夹选择对话框；用户取消时 path 为 null */
export async function pickFolder(): Promise<string | null> {
  const res = await fetch(`${API_BASE}/system/pick-folder`, { method: 'POST' })
  await ensureOk(res, '/system/pick-folder')
  const data = await res.json()
  return data.path ?? null
}

export interface DirListing {
  path: string
  parent: string | null
  dirs: { path: string; name: string }[]
}

/** 目录浏览：path 为空时返回盘符列表（目录选择器用） */
export async function listProjectDir(path: string): Promise<DirListing> {
  const res = await fetch(`${API_BASE}/project/list-dir?path=${encodeURIComponent(path)}`)
  await ensureOk(res, '/project/list-dir')
  return res.json()
}

/* ---------- 文件操作（本地工程右键菜单） ---------- */

export async function createProjectEntry(projectPath: string, filename: string, isDir: boolean): Promise<void> {
  await post<{ status: string }>('/project/create', {
    project_path: projectPath,
    filename,
    is_dir: isDir,
  })
}

export async function renameProjectEntry(projectPath: string, oldPath: string, newPath: string): Promise<void> {
  await post<{ status: string }>('/project/rename', {
    project_path: projectPath,
    old_path: oldPath,
    new_path: newPath,
  })
}

export async function deleteProjectEntry(projectPath: string, filename: string): Promise<void> {
  await post<{ status: string }>('/project/delete', {
    project_path: projectPath,
    filename,
  })
}

/* ---------- 编辑器颜色设置（JSON，存于助手工程根目录） ---------- */

export interface EditorSettingsPayload {
  settings: Record<string, unknown> | null
}

export async function getEditorSettings(): Promise<Record<string, unknown> | null> {
  const res = await fetch(`${API_BASE}/editor-settings`)
  await ensureOk(res, '/editor-settings')
  const data = await res.json()
  return data.settings ?? null
}

export async function saveEditorSettings(settings: Record<string, unknown>): Promise<void> {
  await post<{ status: string }>('/editor-settings', { settings })
}
