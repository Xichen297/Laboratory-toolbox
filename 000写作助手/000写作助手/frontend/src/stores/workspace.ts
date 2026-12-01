import { defineStore } from 'pinia'

const STARTER_CONTENT = [
  '# 论文标题',
  '',
  '## 摘要',
  '',
  '这是一个示例段落，用于演示 Markdown 实时预览。',
  '',
  '## 1. 引言',
  '',
  '### Background',
  '',
  '背景与动机。',
  '',
  '### Related Work',
  '',
  '相关工作。',
  '',
  '### Contribution',
  '',
  '本文贡献。',
  '',
  '## 2. Methodology',
  '',
  '### System Model',
  '',
  '系统模型。',
  '',
  '### Algorithm',
  '',
  '算法描述。',
  '',
  '## 3. Experiment',
  '',
  '实验结果。',
  '',
  '## 4. Conclusion',
  '',
  '结论。',
  '',
  '公式示例：$P(A|B) = \\frac{P(B|A)P(A)}{P(B)}$',
  '',
  '代码示例：',
  '',
  '```python',
  'print("Hello, AI Research Workspace!")',
  '```',
  '',
  '在文本中输入 `@` 试试插入引用。',
  '',
].join('\n')

interface OutlineItem {
  level: number
  text: string
  line: number
  char: number
}

export type EditorMode = 'md' | 'tex' | 'word'
export type PreviewMode = 'preview' | 'pdf' | 'word'

/* ---------- 编辑器颜色设置（键名与默认值参考 VS Code） ---------- */

export interface TokenColors {
  heading: string
  bold: string
  italic: string
  inlineCode: string
  codeBlock: string
  math: string
  link: string
  quote: string
  listMarker: string
  comment: string
}

export interface EditorSettings {
  'editor.foreground': string
  'editor.background': string
  'editorCursor.foreground': string
  'editor.selectionBackground': string
  'editorLineNumber.foreground': string
  'editorLineNumber.activeForeground': string
  'editor.wordWrap': boolean
  'editor.mouseWheelZoom': boolean
  'editor.fontSize': number
  tokenColors: TokenColors
}

/** 默认值取自用户 VS Code 设置：token 色板来自 editor.tokenColorCustomizations，
 *  选区色来自 workbench.colorCustomizations.editor.selectionBackground，
 *  wordWrap=false / mouseWheelZoom=true 与其 editor.* 一致 */
export const DEFAULT_EDITOR_SETTINGS: EditorSettings = {
  'editor.foreground': '',
  'editor.background': '',
  'editorCursor.foreground': '',
  'editor.selectionBackground': '#4fb2ec3e',
  'editorLineNumber.foreground': '',
  'editorLineNumber.activeForeground': '',
  'editor.wordWrap': false,
  'editor.mouseWheelZoom': true,
  'editor.fontSize': 14,
  tokenColors: {
    heading: '#DCDCAA',
    bold: '#9CDCFE',
    italic: '#9CDCFE',
    inlineCode: '#CA8E76',
    codeBlock: '#CA8E76',
    math: '#B5CEA8',
    link: '#9CDCFE',
    quote: '#6A9955',
    listMarker: '#569CD6',
    comment: '#6A9955',
  },
}

const EDITOR_SETTINGS_KEY = 'editor-settings'

function loadLocalEditorSettings(): EditorSettings {
  try {
    const raw = localStorage.getItem(EDITOR_SETTINGS_KEY)
    if (raw) return mergeEditorSettings(JSON.parse(raw))
  } catch {
    // 损坏的本地配置：回退默认
  }
  return JSON.parse(JSON.stringify(DEFAULT_EDITOR_SETTINGS))
}

export function mergeEditorSettings(raw: unknown): EditorSettings {
  const out: EditorSettings = JSON.parse(JSON.stringify(DEFAULT_EDITOR_SETTINGS))
  if (!raw || typeof raw !== 'object') return out
  const obj = raw as Record<string, unknown>
  const strKeys: (keyof EditorSettings)[] = [
    'editor.foreground',
    'editor.background',
    'editorCursor.foreground',
    'editor.selectionBackground',
    'editorLineNumber.foreground',
    'editorLineNumber.activeForeground',
  ]
  for (const k of strKeys) {
    if (typeof obj[k] === 'string') (out[k] as string) = obj[k] as string
  }
  if (typeof obj['editor.wordWrap'] === 'boolean') out['editor.wordWrap'] = obj['editor.wordWrap'] as boolean
  if (typeof obj['editor.mouseWheelZoom'] === 'boolean') out['editor.mouseWheelZoom'] = obj['editor.mouseWheelZoom'] as boolean
  if (typeof obj['editor.fontSize'] === 'number') {
    out['editor.fontSize'] = Math.min(32, Math.max(10, obj['editor.fontSize'] as number))
  }
  if (obj.tokenColors && typeof obj.tokenColors === 'object') {
    out.tokenColors = { ...out.tokenColors, ...(obj.tokenColors as Partial<TokenColors>) }
  }
  return out
}

export const useWorkspaceStore = defineStore('workspace', {
  state: () => ({
    title: 'Untitled Paper',
    content: STARTER_CONTENT,
    /** 上次保存到工程时的内容基线（用于已保存/未保存状态） */
    savedContent: STARTER_CONTENT,
    caretIndex: 0,
    /** 编辑器格式（MD / LaTeX / Word） */
    editorMode: (localStorage.getItem('editor-mode') || 'md') as EditorMode,
    /** 预览格式（实时预览 / PDF / Word） */
    previewMode: (localStorage.getItem('preview-mode') || 'preview') as PreviewMode,
    /** 发给 AI Copilot 的待处理请求，AIAssistant 消费后置空 */
    aiRequest: null as string | null,
    /** 选区附加到 AI 对话的选中文本，发送时与输入的需求组合为一条消息，发送后置空 */
    aiAttachment: null as string | null,
    /** 编辑器颜色设置（JSON 可自定义，参考 VS Code 键名） */
    editorSettings: loadLocalEditorSettings(),
    /** 专注模式：隐藏左右侧栏，只显示编辑器（持久化） */
    focusMode: localStorage.getItem('focus-mode') === '1',
    /** 右侧 AI 面板折叠状态（跨组件共享：选区操作需自动展开） */
    rightCollapsed: localStorage.getItem('ra-collapsed') === '1',
    /** 大纲跳转目标（论文目录中第几个标题），MarkdownEditor 消费后置空 */
    scrollTarget: null as number | null,
  }),

  getters: {
    /** 是否有未保存修改（当前内容 vs 上次保存基线） */
    isDirty(state): boolean {
      return state.content !== state.savedContent
    },

    /** 按当前编辑格式解析标题大纲（md: #/##/###，tex: \section/\subsection），顺序与预览一致 */
    outline(state): OutlineItem[] {
      const lines = state.content.split('\n')
      const items: OutlineItem[] = []
      let charOffset = 0
      for (let i = 0; i < lines.length; i++) {
        let level = 0
        let text = ''
        if (state.editorMode === 'tex') {
          const m = /^\\(sub)?section\{([^}]*)\}/.exec(lines[i])
          if (m) {
            level = m[1] ? 2 : 1
            text = m[2].trim()
          }
        } else {
          const m = /^(#{1,3})\s+(.*)$/.exec(lines[i])
          if (m) {
            level = m[1].length
            text = m[2].trim()
          }
        }
        if (level > 0) {
          items.push({ level, text, line: i, char: charOffset + lines[i].length })
        }
        charOffset += lines[i].length + 1
      }
      return items
    },

    /** 光标所在章节在大纲中的下标（不在任何章节内时为 -1） */
    currentSectionIndex(state): number {
      const caretLine = state.content.slice(0, state.caretIndex).split('\n').length - 1
      let idx = -1
      for (let i = 0; i < this.outline.length; i++) {
        if (this.outline[i].line <= caretLine) idx = i
        else break
      }
      return idx
    },

    currentSection(): string {
      return this.currentSectionIndex >= 0 ? this.outline[this.currentSectionIndex].text : '未命名章节'
    },

    /** 当前章节的正文（到下一个标题为止），截断 800 字供 AI 使用 */
    currentSectionText(): string {
      const idx = this.currentSectionIndex
      if (idx < 0) return ''
      const lines = this.content.split('\n')
      const start = this.outline[idx].line
      const end = idx + 1 < this.outline.length ? this.outline[idx + 1].line : lines.length
      return lines.slice(start, end).join('\n').slice(0, 800)
    },

    /** 字数：中文按字、英文按词 */
    wordCount(): number {
      const text = this.content
        .replace(/```[\s\S]*?```/g, ' ')
        .replace(/[$`#*_>[\]-]/g, ' ')
      const cjk = (text.match(/[一-鿿]/g) || []).length
      const latin = (text.match(/[A-Za-z0-9]+/g) || []).length
      return cjk + latin
    },

    /** 文中 [@...] 引用数量 */
    citationCount(): number {
      return (this.content.match(/\[@[^\]]+\]/g) || []).length
    },

    /** 完成度：按字数估算（满 1500 词视为 100%） */
    progress(): number {
      return Math.min(100, Math.round((this.wordCount / 1500) * 100))
    },
  },

  actions: {
    setTitle(title: string) {
      this.title = title
    },

    setContent(content: string) {
      this.content = content
    },

    setCaretIndex(index: number) {
      this.caretIndex = index
    },

    /** 应用编辑器设置：本地缓存 + 后端 JSON 持久化 */
    setEditorSettings(raw: unknown) {
      this.editorSettings = mergeEditorSettings(raw)
      localStorage.setItem(EDITOR_SETTINGS_KEY, JSON.stringify(this.editorSettings))
      import('@/api/backend').then(({ saveEditorSettings }) => {
        saveEditorSettings(this.editorSettings as unknown as Record<string, unknown>).catch(() => {
          // 后端未启动时仅保存在本地
        })
      })
    },

    /** 启动时从后端读取 JSON 设置（后端不可用则用本地） */
    async fetchEditorSettings() {
      try {
        const { getEditorSettings } = await import('@/api/backend')
        const remote = await getEditorSettings()
        if (remote) this.setEditorSettings(remote)
      } catch {
        // 后端未启动：沿用本地
      }
    },

    /** Ctrl+滚轮缩放字号（对应 VS Code editor.mouseWheelZoom） */
    zoomEditorFont(delta: number) {
      const size = Math.min(32, Math.max(10, this.editorSettings['editor.fontSize'] + delta))
      if (size !== this.editorSettings['editor.fontSize']) {
        this.setEditorSettings({ ...this.editorSettings, 'editor.fontSize': size })
      }
    },

    /** Alt+Z 切换编辑器自动换行（持久化到编辑器设置） */
    toggleEditorWordWrap() {
      const current = this.editorSettings['editor.wordWrap']
      this.setEditorSettings({ ...this.editorSettings, 'editor.wordWrap': !current })
    },

    /** 切换专注模式（持久化） */
    toggleFocusMode() {
      this.focusMode = !this.focusMode
      localStorage.setItem('focus-mode', this.focusMode ? '1' : '0')
    },

    /** 保存成功后调用：把当前内容记为已保存基线 */
    markSaved() {
      this.savedContent = this.content
    },

    setEditorMode(mode: EditorMode) {
      this.editorMode = mode
      localStorage.setItem('editor-mode', mode)
    },

    setPreviewMode(mode: PreviewMode) {
      this.previewMode = mode
      localStorage.setItem('preview-mode', mode)
    },

    /**
     * 在光标处把当前正在输入的 @ 片段（如 @Ngo）替换为引用 token（如 [@Ngo2017]）。
     */
    insertCitation(token: string) {
      const caret = this.caretIndex
      let start = caret
      while (start > 0 && /[^\s\n]/.test(this.content[start - 1])) {
        start--
      }
      const before = this.content.slice(0, start)
      const after = this.content.slice(caret).replace(/^\s+/, '')
      this.content = `${before}${token} ${after}`
      this.caretIndex = start + token.length + 1
    },

    /** 在光标处直接插入文本（不替换已有内容），并推进光标 */
    insertAtCaret(text: string) {
      const caret = this.caretIndex
      this.content = this.content.slice(0, caret) + text + this.content.slice(caret)
      this.caretIndex = caret + text.length
    },

    /** 向 AI Copilot 发起请求（模拟） */
    requestAI(question: string) {
      this.aiRequest = question
    },

    /** 把选中的文字附加到 AI 对话（输入框上方显示为 chip），发送时与输入需求组合；传 null 清除 */
    setAiAttachment(text: string | null) {
      this.aiAttachment = text
    },

    /** 展开右侧 AI 面板（选区操作自动调用，确保对话可见） */
    expandAssistant() {
      this.rightCollapsed = false
      localStorage.setItem('ra-collapsed', '0')
    },

    /** 从论文目录跳转到第 i 个章节：同步光标并请求预览区滚动 */
    jumpTo(i: number) {
      const item = this.outline[i]
      if (!item) return
      this.caretIndex = item.char
      this.scrollTarget = i
    },

    clearScrollTarget() {
      this.scrollTarget = null
    },
  },
})
