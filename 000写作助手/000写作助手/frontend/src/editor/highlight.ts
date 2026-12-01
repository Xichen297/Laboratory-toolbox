// 编辑器 Markdown 语法着色：生成高亮 HTML 层，叠加在透明文字的 textarea 之下。
// 颜色来自用户 VS Code 设置（editor.tokenColorCustomizations 调色板）。

export function escapeHtml(s: string): string {
  return s
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

interface Colors {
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

const RE = new RegExp(
  [
    /(```[\s\S]*?```|~~~[\s\S]*?~~~)/.source, // 1 围栏代码块
    /(^[ \t]*#{1,6}[ \t].*$)/.source, // 2 标题
    /(^[ \t]*>[^\n]*)/.source, // 3 引用
    /(<!--[\s\S]*?-->)/.source, // 4 HTML 注释
    /(`[^`\n]+`)/.source, // 5 行内代码
    /(\$\$[\s\S]*?\$\$|\$[^$\n]+\$)/.source, // 6 数学
    /(\*\*[^*\n]+\*\*|__[^_\n]+__)/.source, // 7 加粗
    /(\*[^*\n]+\*)/.source, // 8 斜体
    /(\[[^\]\n]*\]\([^)\n]+\))/.source, // 9 链接
    /(^[ \t]*(?:[-*+]|\d+\.)[ \t])/.source, // 10 列表标记
  ].join('|'),
  'gm',
)

function span(color: string, text: string, italic = false): string {
  const st = `color:${color}${italic ? ';font-style:italic' : ''}`
  return `<span style="${st}">${escapeHtml(text)}</span>`
}

function colorFor(groupIndex: number, c: Colors): { color: string; italic?: boolean } {
  switch (groupIndex) {
    case 1: return { color: c.codeBlock }
    case 2: return { color: c.heading }
    case 3: return { color: c.quote, italic: true }
    case 4: return { color: c.comment, italic: true }
    case 5: return { color: c.inlineCode }
    case 6: return { color: c.math }
    case 7: return { color: c.bold }
    case 8: return { color: c.italic }
    case 9: return { color: c.link }
    case 10: return { color: c.listMarker }
    default: return { color: '' }
  }
}

/** 把 Markdown 源码转为带 token 颜色的 HTML（其余文本仅转义）。 */
export function highlightMarkdown(src: string, c: Colors): string {
  let out = ''
  let last = 0
  RE.lastIndex = 0
  let m: RegExpExecArray | null
  while ((m = RE.exec(src)) !== null) {
    // 捕获了空串（列表标记等）避免死循环
    if (m[0].length === 0) {
      RE.lastIndex++
      continue
    }
    if (m.index > last) out += escapeHtml(src.slice(last, m.index))
    let gi = 0
    for (let i = 1; i < m.length; i++) {
      if (m[i] !== undefined) {
        gi = i
        break
      }
    }
    const { color, italic } = colorFor(gi, c)
    out += span(color || '#D4D4D4', m[0], italic)
    last = m.index + m[0].length
  }
  if (last < src.length) out += escapeHtml(src.slice(last))
  return out
}
