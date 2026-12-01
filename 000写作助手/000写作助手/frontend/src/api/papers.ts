// 文献助手 Flask 服务地址，可在工程根目录 .env 中通过 VITE_LITERATURE_API 覆盖
export const API_BASE = import.meta.env.VITE_LITERATURE_API || '/lit'

// 文献管理前端（000全栈开发学习/Front-end）地址，点击文献卡片跳转到该前端的 /paper/:id 详情页
export const LIT_FRONTEND_URL =
  import.meta.env.VITE_LIT_FRONTEND_URL ||
  (typeof window !== 'undefined'
    ? `${window.location.protocol}//${window.location.hostname}:5173`
    : 'http://localhost:5173')

export interface Paper {
  id: number
  title: string
  authors: string
  published: string
  abstract: string
}

export interface PaperSearchParams {
  q?: string
  sort?: string
  page?: number
  per_page?: number
  /** 论文类型（keyword），Flask 端按 keyword 精确匹配 */
  category?: string
}

export interface CategoryTag {
  name: string
  count: number
}

export interface PaperSearchResult {
  papers: Paper[]
  total: number
  categories?: CategoryTag[]
}

export async function searchPapers(
  params: PaperSearchParams = {},
): Promise<PaperSearchResult> {
  const query = new URLSearchParams()
  if (params.q) query.set('q', params.q)
  if (params.sort) query.set('sort', params.sort)
  if (params.page) query.set('page', String(params.page))
  if (params.category) query.set('category', params.category)
  query.set('per_page', String(params.per_page ?? 50))
  const res = await fetch(`${API_BASE}/api/papers?${query.toString()}`)
  if (!res.ok) throw new Error(`论文搜索接口返回 ${res.status}`)
  const data = await res.json()
  return { papers: data.papers, total: data.total, categories: data.categories }
}

/** 论文详情（含 arXiv / PDF 链接等扩展字段） */
export interface PaperDetail extends Paper {
  arxiv_url?: string
  pdf_url?: string
  keyword?: string
}

export async function getPaper(id: number): Promise<PaperDetail> {
  const res = await fetch(`${API_BASE}/api/papers/${id}`)
  if (!res.ok) throw new Error(`论文详情接口返回 ${res.status}`)
  const data = await res.json()
  return data.paper
}

/** 论文年份（published 为 YYYY-MM-DD） */
export function yearOf(p: Paper): string {
  return p.published.slice(0, 4)
}

/** 第一作者的姓（用于生成 [@Ngo2017] 形式的引用键） */
export function firstAuthorSurname(p: Paper): string {
  const first = p.authors.split(',')[0].trim()
  return first.split(/\s+/).pop() ?? first
}

export function citationKey(p: Paper): string {
  return `${firstAuthorSurname(p)}${yearOf(p)}`
}

/** 展示作者列表：超过 2 位作者时折叠为 "前两位等" */
export function displayAuthors(p: Paper, max = 2): string {
  const list = p.authors
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean)
  if (list.length <= max) return list.join(', ')
  return `${list.slice(0, max).join(', ')} 等`
}
