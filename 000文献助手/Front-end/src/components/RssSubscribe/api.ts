/**
 * 每日论文 RSS 订阅 - 接口层
 *
 * 请求后端 GET /api/rss/info（由 Back-end.py 注册的 rss blueprint 提供），
 * vite.config.ts 已配置 /api 代理到 http://127.0.0.1:6173，联调无需额外配置。
 *
 * 接口约定：
 *   返回：{
 *     "status":     "success",
 *     "rss_url":    "http://<host>/rss/feed",   // 完整订阅地址（动态生成）
 *     "rss_path":   "/rss/feed",                // 相对路径
 *     "title":      "Daily Paper Update",
 *     "description":"Daily newly crawled papers",
 *     "last_update":"2026-08-24"                // 当天日期
 *   }
 */

/** RSS 订阅信息 */
export interface RssInfo {
  status: string
  rss_url: string
  rss_path: string
  title: string
  description: string
  last_update: string
}

/** 接口地址前缀：走 vite 代理 /api → http://127.0.0.1:6173（Back-end.py） */
const API_BASE = '/api'

/** 请求 RSS 订阅信息（弹窗展示用） */
export async function requestRssInfo(): Promise<RssInfo> {
  let resp: Response
  try {
    resp = await fetch(`${API_BASE}/rss/info`)
  } catch (e) {
    throw new Error(`无法连接后端服务：${e instanceof Error ? e.message : String(e)}`)
  }
  if (!resp.ok) {
    throw new Error(`RSS 接口返回错误（HTTP ${resp.status}）：${(await resp.text()).slice(0, 200)}`)
  }
  const data = (await resp.json()) as Partial<RssInfo>
  if (typeof data.rss_url !== 'string') {
    throw new Error('RSS 接口返回格式异常：缺少 rss_url 字段')
  }
  return data as RssInfo
}
