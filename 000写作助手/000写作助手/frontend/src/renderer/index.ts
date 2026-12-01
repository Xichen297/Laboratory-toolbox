import MarkdownIt from 'markdown-it'
import texmath from 'markdown-it-texmath'
import katex from 'katex'

const md = new MarkdownIt({ html: false, linkify: true, typographer: true })
md.use(texmath, {
  engine: katex,
  delimiters: 'dollars',
  katexOptions: { throwOnError: false },
})

// 预览标题注入 sec-N 锚点 id，与论文目录（store.outline）顺序一致
let headingSeq = 0
md.renderer.rules.heading_open = (tokens, idx) => {
  const token = tokens[idx]
  const line = token.map ? token.map[0] + 1 : ''
  return `<${tokens[idx].tag} id="sec-${headingSeq++}"${line ? ` data-line="${line}"` : ''}>`
}

// 顶层块级元素注入源码行号（data-line），预览区左侧显示
const defaultRenderToken = md.renderer.renderToken.bind(md.renderer)
md.renderer.renderToken = (tokens, idx, options) => {
  const token = tokens[idx]
  if (token.level === 0 && token.nesting === 1 && token.map) {
    token.attrSet('data-line', String(token.map[0] + 1))
  }
  return defaultRenderToken(tokens, idx, options)
}

// ```mermaid 代码块渲染为图表容器（PreviewPanel 中调用 mermaid.run 转成 SVG）
md.renderer.rules.fence = (tokens, idx) => {
  const token = tokens[idx]
  const info = (token.info || '').trim().split(/\s+/)[0]
  if (info === 'mermaid') {
    return `<div class="mermaid">${md.utils.escapeHtml(token.content)}</div>`
  }
  return `<pre class="hljs"><code>${md.utils.escapeHtml(token.content)}</code></pre>`
}

/** 找出围栏代码块范围，避免误删代码示例里的 HTML 注释 */
function getFenceRanges(source: string): Array<{ start: number; end: number }> {
  const ranges: Array<{ start: number; end: number }> = []
  const lines = source.split('\n')
  let offset = 0
  let opening: { marker: string; start: number } | null = null

  for (const line of lines) {
    const start = offset
    const end = offset + line.length + 1
    const fence = line.match(/^ {0,3}(`{3,}|~{3,})/)
    if (opening) {
      if (fence && fence[1][0] === opening.marker[0] && fence[1].length >= opening.marker.length && line.trim() === fence[1]) {
        ranges.push({ start: opening.start, end })
        opening = null
      }
    } else if (fence) {
      opening = { marker: fence[1], start }
    }
    offset = end
  }
  if (opening) ranges.push({ start: opening.start, end: source.length })
  return ranges
}

/** 用空白替换 HTML 注释并保留换行，防止预览显示注释且行号映射不漂移 */
function blankHtmlComments(source: string): string {
  const fences = getFenceRanges(source)
  return source.replace(/<!--[\s\S]*?-->/g, (match, offset: number) => {
    if (fences.some((range) => offset >= range.start && offset < range.end)) return match
    return match.replace(/[^\n]/g, ' ')
  })
}

export function renderMarkdown(content: string): string {
  headingSeq = 0
  return md.render(blankHtmlComments(content))
}

/** 编辑格式与预览格式（转换逻辑为后续接入真实引擎预留） */
export type EditorFormat = 'md' | 'tex' | 'word'
export type PreviewFormat = 'preview' | 'pdf' | 'word'

export interface PreviewRenderer {
  render(content: string): string
}

/** 预留：LaTeX → PDF、Word 渲染等转换器在此注册 */
export const rendererRegistry: Partial<Record<EditorFormat, PreviewRenderer>> = {}
