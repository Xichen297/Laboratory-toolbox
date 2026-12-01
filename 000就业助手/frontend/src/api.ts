import type { EventListResponse, Job, JobListResponse, Profile, SourceItem, Stats } from './types'

const BASE = '/api'

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!res.ok) {
    throw new Error(`请求失败: ${res.status} ${res.statusText}`)
  }
  return res.json() as Promise<T>
}

export interface JobQuery {
  search?: string
  type?: string
  category?: string
  favorite?: boolean
  unread?: boolean
  high_match?: boolean
  sort?: string
  page?: number
  page_size?: number
}

export function fetchJobs(query: JobQuery): Promise<JobListResponse> {
  const params = new URLSearchParams()
  Object.entries(query).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '' && v !== false) {
      params.set(k, String(v))
    }
  })
  const qs = params.toString()
  return request<JobListResponse>(`/jobs${qs ? `?${qs}` : ''}`)
}

export function fetchJob(id: number): Promise<Job> {
  return request<Job>(`/jobs/${id}`)
}

export function toggleFavorite(id: number): Promise<Job> {
  return request<Job>(`/jobs/${id}/favorite`, { method: 'POST' })
}

export function markRead(id: number): Promise<Job> {
  return request<Job>(`/jobs/${id}/read`, { method: 'POST' })
}

export function fetchEvents(range?: string): Promise<EventListResponse> {
  const qs = range ? `?range=${range}` : ''
  return request<EventListResponse>(`/events${qs}`)
}

export function fetchSources(): Promise<SourceItem[]> {
  return request<SourceItem[]>('/sources')
}

export function fetchStats(): Promise<Stats> {
  return request<Stats>('/stats')
}

export function triggerCrawl(): Promise<{ results: any[] }> {
  return request<{ results: any[] }>('/crawl', { method: 'POST' })
}

export function fetchProfile(): Promise<Profile> {
  return request<Profile>('/settings/profile')
}

export function updateProfile(profile: Partial<Profile>): Promise<Profile> {
  return request<Profile>('/settings/profile', {
    method: 'PUT',
    body: JSON.stringify(profile),
  })
}
