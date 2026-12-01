import { defineStore } from 'pinia'
import { openProject, readProjectFile, type ProjectFile } from '@/api/backend'

export interface OpenedProject {
  path: string
  name: string
  files: ProjectFile[]
  currentFile: string
}

interface PersistedProject {
  path: string
  currentFile?: string
}

const STORAGE_KEY = 'projectPaths'

function loadPersisted(): PersistedProject[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    // 兼容旧版：纯路径字符串数组
    if (Array.isArray(parsed) && parsed.every((p) => typeof p === 'string')) {
      return parsed.map((p) => ({ path: p as string }))
    }
    return parsed as PersistedProject[]
  } catch {
    return []
  }
}

export const useProjectStore = defineStore('project', {
  state: () => ({
    /** 已打开的工程列表（多工程，类似 VSCode 多根工作区） */
    projects: [] as OpenedProject[],
    /** 当前激活工程路径 */
    activePath: '',
    /** 启动恢复时已不存在的工程路径（用于友好提示） */
    missingPaths: [] as string[],
  }),

  getters: {
    activeProject(state): OpenedProject | undefined {
      return state.projects.find((p) => p.path === state.activePath)
    },
  },

  actions: {
    _persist() {
      const data: PersistedProject[] = this.projects.map((p) => ({
        path: p.path,
        currentFile: p.currentFile || undefined,
      }))
      localStorage.setItem(STORAGE_KEY, JSON.stringify(data))
    },

    /** 打开工程：已打开过则切换为激活，否则加入列表 */
    async addProject(path: string) {
      const info = await openProject(path)
      const existing = this.projects.find((p) => p.path === info.path)
      if (existing) {
        this.activePath = existing.path
        existing.files = info.files
      } else {
        this.projects.push({
          path: info.path,
          name: info.name,
          files: info.files,
          currentFile: info.default_file ?? '',
        })
        this.activePath = info.path
      }
      this.missingPaths = this.missingPaths.filter((p) => p !== info.path)
      this._persist()
      return info
    },

    /** 刷新工程文件列表（不改变当前文件） */
    async refreshProject(path: string) {
      const proj = this.projects.find((p) => p.path === path)
      if (!proj) return
      const info = await openProject(path)
      proj.files = info.files
    },

    /** 从列表移除工程（不删除磁盘文件） */
    removeProject(path: string) {
      this.projects = this.projects.filter((p) => p.path !== path)
      if (this.activePath === path) {
        this.activePath = this.projects[0]?.path ?? ''
      }
      this.missingPaths = this.missingPaths.filter((p) => p !== path)
      this._persist()
    },

    setActive(path: string) {
      this.activePath = path
    },

    /** 读取工程内文件内容并设为该工程的当前文件（持久记忆上次打开的文件） */
    async loadFile(path: string, filename: string): Promise<string> {
      const data = await readProjectFile(path, filename)
      const proj = this.projects.find((p) => p.path === path)
      if (proj) {
        proj.currentFile = filename
        this._persist()
      }
      return data.content
    },

    /** 启动时恢复上次打开的工程列表；不存在的目录记入 missingPaths 供界面提示 */
    async restore() {
      const persisted = loadPersisted()
      const missing: string[] = []
      for (const item of persisted) {
        try {
          await this.addProject(item.path)
          const proj = this.projects.find((p) => p.path === item.path)
          if (proj && item.currentFile) proj.currentFile = item.currentFile
        } catch {
          missing.push(item.path)
        }
      }
      this.missingPaths = missing
    },
  },
})
