<script setup lang="ts">
/**
 * MarkdownText - 轻量级 Markdown 渲染器
 *
 * 项目未引入 Markdown 依赖，这里用安全转义 + 白名单标签的方式
 * 渲染常见 Markdown 语法：
 *   代码块 / 行内代码 / 标题 / 粗体 / 斜体 / 删除线 / 列表 / 引用 /
 *   链接 / 表格 / 行内公式($...$) / 块级公式($$...$$)
 *
 * 安全说明：所有文本先做 HTML 转义，再替换为白名单标签，杜绝 XSS。
 * 公式按纯文本样式展示；如需真正的 LaTeX 渲染，后续可接入 KaTeX。
 */
import { computed } from 'vue'

const props = defineProps<{
  text: string
}>()

// ---------- 工具 ----------

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function safeLink(href: string, text: string): string {
  // 仅放行 http/https/mailto 链接，其余协议（如 javascript:）原样输出文本
  if (/^(https?:|mailto:)/i.test(href)) {
    return `<a href="${href}" target="_blank" rel="noopener noreferrer">${text}</a>`
  }
  return text
}

// ---------- 行内渲染（入参必须已转义） ----------

function renderInline(s: string): string {
  // 行内代码 / 行内公式先占位保护，避免其中的 * _ 等符号被后续规则误处理
  // 占位符使用私有区字符 （用户文本几乎不可能出现）
  const PLACEHOLDER = ''
  const tokens: string[] = []
  s = s.replace(/`([^`\n]+)`/g, (_, code: string) => {
    tokens.push(`<code>${code}</code>`)
    return `${PLACEHOLDER}${tokens.length - 1}${PLACEHOLDER}`
  })
  s = s.replace(/\$([^$\n]+)\$/g, (_, math: string) => {
    tokens.push(`<span class="ai-chat-md-math-inline">${math.trim()}</span>`)
    return `${PLACEHOLDER}${tokens.length - 1}${PLACEHOLDER}`
  })
  s = s.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>')
  s = s.replace(/\*([^*\n]+)\*/g, '<em>$1</em>')
  s = s.replace(/~~([^~\n]+)~~/g, '<del>$1</del>')
  s = s.replace(/\[([^\]\n]+)\]\(([^)\s]+)\)/g, (_, text: string, href: string) =>
    safeLink(href, text),
  )
  // 还原占位符
  return s.replace(new RegExp(`${PLACEHOLDER}(\\d+)${PLACEHOLDER}`, 'g'), (_, n: string) => {
    return tokens[Number(n)] ?? ''
  })
}

// ---------- 块级解析 ----------

function isTableLine(line: string): boolean {
  const t = line.trim()
  return t.startsWith('|') && t.endsWith('|') && t.length > 2
}

function tableCells(line: string): string[] {
  return line
    .trim()
    .replace(/^\|/, '')
    .replace(/\|$/, '')
    .split('|')
    .map((c) => c.trim())
}

function renderMarkdown(src: string): string {
  const lines = src.replace(/\r\n?/g, '\n').split('\n')
  const html: string[] = []
  let i = 0

  while (i < lines.length) {
    const line = lines[i] ?? ''
    const trimmed = line.trim()

    // 代码块 ```lang ... ```
    const fence = /^```([\w-]*)\s*$/.exec(trimmed)
    if (fence) {
      const lang = fence[1] ?? ''
      const buf: string[] = []
      i++
      while (i < lines.length && !(lines[i] ?? '').trim().startsWith('```')) {
        buf.push(lines[i] ?? '')
        i++
      }
      i++ // 跳过结束标记
      html.push(
        `<div class="ai-chat-md-code">` +
          `<div class="ai-chat-md-code-head">${lang ? escapeHtml(lang) : 'code'}</div>` +
          `<pre><code>${escapeHtml(buf.join('\n'))}</code></pre>` +
          `</div>`,
      )
      continue
    }

    // 块级公式 $$ ... $$（可同行结束，也可跨行）
    if (trimmed.startsWith('$$')) {
      const buf: string[] = []
      if (trimmed.length > 4 && trimmed.endsWith('$$')) {
        buf.push(trimmed.slice(2, -2).trim())
        i++
      } else {
        buf.push(trimmed.slice(2).trim())
        i++
        while (i < lines.length && !(lines[i] ?? '').includes('$$')) {
          buf.push((lines[i] ?? '').trim())
          i++
        }
        if (i < lines.length) {
          const tail = (lines[i] ?? '').split('$$')[0] ?? ''
          buf.push(tail.trim())
        }
        i++
      }
      html.push(`<div class="ai-chat-md-math">${escapeHtml(buf.join(' '))}</div>`)
      continue
    }

    // 表格
    if (isTableLine(line)) {
      const rows: string[][] = []
      while (i < lines.length && isTableLine(lines[i] ?? '')) {
        rows.push(tableCells(lines[i] ?? ''))
        i++
      }
      let header: string[] = []
      let body = rows
      // 第二行为分隔行 |---|:---| 时作为表头结构
      if (rows.length >= 2 && (rows[1] ?? []).every((c) => /^:?-{2,}:?$/.test(c))) {
        header = rows[0] ?? []
        body = rows.slice(2)
      } else {
        header = []
        body = rows
      }
      const headHtml = header.length
        ? `<thead><tr>${header.map((c) => `<th>${renderInline(escapeHtml(c))}</th>`).join('')}</tr></thead>`
        : ''
      const bodyHtml = body
        .map(
          (row) =>
            `<tr>${row.map((c) => `<td>${renderInline(escapeHtml(c))}</td>`).join('')}</tr>`,
        )
        .join('')
      html.push(`<div class="ai-chat-md-table"><table>${headHtml}<tbody>${bodyHtml}</tbody></table></div>`)
      continue
    }

    // 标题
    const heading = /^(#{1,6})\s+(.*)$/.exec(trimmed)
    if (heading) {
      const level = heading[1]?.length ?? 3
      html.push(`<h${level}>${renderInline(escapeHtml(heading[2] ?? ''))}</h${level}>`)
      i++
      continue
    }

    // 引用
    if (trimmed.startsWith('>')) {
      const buf: string[] = []
      while (i < lines.length && (lines[i] ?? '').trim().startsWith('>')) {
        buf.push((lines[i] ?? '').trim().replace(/^>\s?/, ''))
        i++
      }
      html.push(`<blockquote>${renderInline(escapeHtml(buf.join(' ')))}</blockquote>`)
      continue
    }

    // 无序列表
    if (/^[-*+]\s+/.test(trimmed)) {
      const items: string[] = []
      while (i < lines.length && /^[-*+]\s+/.test((lines[i] ?? '').trim())) {
        items.push(renderInline(escapeHtml((lines[i] ?? '').trim().replace(/^[-*+]\s+/, ''))))
        i++
      }
      html.push(`<ul>${items.map((item) => `<li>${item}</li>`).join('')}</ul>`)
      continue
    }

    // 有序列表
    if (/^\d+[.)]\s+/.test(trimmed)) {
      const items: string[] = []
      while (i < lines.length && /^\d+[.)]\s+/.test((lines[i] ?? '').trim())) {
        items.push(renderInline(escapeHtml((lines[i] ?? '').trim().replace(/^\d+[.)]\s+/, ''))))
        i++
      }
      html.push(`<ol>${items.map((item) => `<li>${item}</li>`).join('')}</ol>`)
      continue
    }

    // 空行
    if (!trimmed) {
      i++
      continue
    }

    // 普通段落（合并到下一个空行/块级结构前）
    const para: string[] = []
    while (i < lines.length) {
      const t = (lines[i] ?? '').trim()
      if (!t) break
      if (
        /^```|^\$\$/.test(t) ||
        /^(#{1,6})\s+/.test(t) ||
        t.startsWith('>') ||
        /^[-*+]\s+/.test(t) ||
        /^\d+[.)]\s+/.test(t) ||
        isTableLine(t)
      ) {
        break
      }
      para.push(t)
      i++
    }
    html.push(`<p>${renderInline(escapeHtml(para.join(' ')))}</p>`)
  }

  return html.join('\n')
}

const html = computed(() => renderMarkdown(props.text ?? ''))
</script>

<template>
  <!-- 内容已由 renderMarkdown 做安全转义与白名单标签替换 -->
  <div class="ai-chat-md" v-html="html"></div>
</template>
