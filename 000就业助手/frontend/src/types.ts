export interface PositionDetail {
  name: string
  salary?: string
  location?: string
  type?: string
  degree?: string
  major?: string
  batch?: string
  industry?: string
  nature?: string
  url?: string
}

export interface Job {
  id: number
  title: string
  company: string
  position: string[]
  position_details: PositionDetail[]
  type: string
  category: string[]
  description: string
  requirements: string[]
  degree: string[]
  majors: string[]
  locations: string[]
  salary: string
  publish_time: string | null
  deadline: string | null
  source_id: string
  source_url: string
  original_url: string
  application_url: string
  source_urls: string[]
  match_score: number
  match_reasons: string[]
  is_read: boolean
  is_favorite: boolean
  duplicate_count: number
  created_at: string
  updated_at: string
}

export interface EventItem {
  id: number
  title: string
  company: string
  event_type: string
  start_time: string | null
  end_time: string | null
  location: string
  campus: string
  online: boolean
  registration_url: string
  description: string
  source_id: string
  source_url: string
  created_at: string
}

export interface JobListResponse {
  total: number
  items: Job[]
  page: number
  page_size: number
}

export interface EventListResponse {
  total: number
  items: EventItem[]
  page: number
  page_size: number
}

export interface SourceItem {
  id: string
  name: string
  enabled: boolean
  type: string
  url: string
  interval: number
  category: string
  last_run_at: string | null
  last_status: string
  last_message: string
  last_new_count: number
}

export interface Stats {
  total_jobs: number
  total_events: number
  today_jobs: number
  today_events: number
  high_match: number
  favorite: number
  unread: number
  type_stats: Record<string, number>
}

export interface Profile {
  id: number
  degree: string[]
  majors: string[]
  target_companies: string[]
  target_positions: string[]
  locations: string[]
}
