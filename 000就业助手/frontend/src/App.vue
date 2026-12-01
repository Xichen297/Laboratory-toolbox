<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  fetchEvents,
  fetchJobs,
  fetchSources,
  fetchStats,
  markRead,
  toggleFavorite,
  triggerCrawl,
} from './api'
import type { EventItem, Job, PositionDetail, SourceItem, Stats } from './types'

// ---------- 状态 ----------
const activeTab = ref<'jobs' | 'events'>('jobs')
const search = ref('')
const currentFilter = ref('all') // all / high / 校招 / 社招 / 实习 / 网申 / favorite
const sort = ref('created_at_desc')
const sortOptions = [
  { value: 'created_at_desc', label: '最新发布' },
  { value: 'match_score', label: '匹配度优先' },
  { value: 'deadline', label: '截止时间最近' },
  { value: 'company', label: '公司名排序' },
]

const jobs = ref<Job[]>([])
const events = ref<EventItem[]>([])
const stats = ref<Stats | null>(null)
const sources = ref<SourceItem[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 20

const loading = ref(false)
const crawling = ref(false)
const detailVisible = ref(false)
const detailJob = ref<Job | null>(null)

const eventRange = ref('')
let searchTimer: number | undefined

const sourceMap = computed(() => {
  const map: Record<string, string> = {}
  for (const source of sources.value) {
    map[source.id] = source.name
  }
  return map
})

// ---------- 过滤器 ----------
const filters = [
  { key: 'all', label: '全部' },
  { key: 'high', label: '高匹配' },
  { key: '校招', label: '校招' },
  { key: '社招', label: '社招' },
  { key: '实习', label: '实习' },
  { key: '网申', label: '网申' },
  { key: 'favorite', label: '收藏' },
]

// ---------- 加载数据 ----------
async function loadJobs() {
  loading.value = true
  try {
    const query: any = {
      search: search.value || undefined,
      sort: sort.value,
      page: page.value,
      page_size: pageSize,
    }
    if (currentFilter.value === 'high') {
      query.high_match = true
    } else if (currentFilter.value === 'favorite') {
      query.favorite = true
    } else if (currentFilter.value !== 'all') {
      query.type = currentFilter.value
    }
    const res = await fetchJobs(query)
    jobs.value = res.items
    total.value = res.total
  } catch (e: any) {
    ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}

async function loadEvents() {
  try {
    const res = await fetchEvents(eventRange.value || undefined)
    events.value = res.items
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

async function loadStats() {
  try {
    stats.value = await fetchStats()
  } catch {
    /* ignore */
  }
}

async function loadSources() {
  try {
    sources.value = await fetchSources()
  } catch {
    /* ignore */
  }
}

// ---------- 交互 ----------
function selectFilter(key: string) {
  currentFilter.value = key
  page.value = 1
  loadJobs()
}

function onSearch() {
  page.value = 1
  loadJobs()
}

function onSearchInput() {
  if (searchTimer) window.clearTimeout(searchTimer)
  searchTimer = window.setTimeout(() => {
    onSearch()
  }, 300)
}

function onSortChange() {
  page.value = 1
  loadJobs()
}

async function onToggleFavorite(job: Job) {
  const updated = await toggleFavorite(job.id)
  job.is_favorite = updated.is_favorite
}

async function onMarkRead(job: Job) {
  if (job.is_read) return
  const updated = await markRead(job.id)
  job.is_read = updated.is_read
}

function openDetail(job: Job) {
  detailJob.value = job
  detailVisible.value = true
  if (!job.is_read) {
    onMarkRead(job)
  }
}

function downloadIcs(id: number) {
  window.open(`/api/events/${id}/ics`, '_blank')
}

function openUrl(url: string) {
  if (url) window.open(url, '_blank')
}

async function onCrawl() {
  crawling.value = true
  ElMessage.info('开始抓取，请稍候…')
  try {
    const res = await triggerCrawl()
    const failed = res.results.filter((r) => r.status === 'failed')
    if (failed.length) {
      ElMessage.warning(`抓取完成，${failed.length} 个源失败`)
    } else {
      ElMessage.success(`抓取完成，共 ${res.results.length} 个源`)
    }
    await Promise.all([loadJobs(), loadEvents(), loadStats(), loadSources()])
  } catch (e: any) {
    ElMessage.error(e.message)
  } finally {
    crawling.value = false
  }
}

// ---------- 工具 ----------
function formatDate(d: string | null): string {
  if (!d) return '—'
  const date = new Date(d)
  return `${date.getMonth() + 1}月${date.getDate()}日`
}

function formatTime(d: string | null): string {
  if (!d) return ''
  const date = new Date(d)
  return `${date.getHours().toString().padStart(2, '0')}:${date.getMinutes().toString().padStart(2, '0')}`
}

function typeColor(type: string): string {
  const map: Record<string, string> = {
    校招: 'success',
    社招: 'primary',
    实习: 'warning',
    网申: 'info',
  }
  return (map[type] || 'info') as any
}

function eventDay(e: EventItem): string {
  if (!e.start_time) return ''
  const d = new Date(e.start_time)
  return `${d.getMonth() + 1}月${d.getDate()}日`
}

function sourceName(sourceId: string): string {
  return sourceMap.value[sourceId] || sourceId || '未知来源'
}

function displayJobTitle(job: Job): string {
  if (!job.title) return job.company || '未命名岗位'
  if (!job.company || job.title === job.company || job.title.includes(job.company)) {
    return job.title
  }
  return `${job.company} · ${job.title}`
}

function jobPositionNames(job: Job): PositionDetail[] {
  if (job.position_details?.length) {
    return job.position_details
  }
  return job.position.map((name) => ({ name }))
}

function positionDetails(job: Job): PositionDetail[] {
  return job.position_details || []
}

function jobPositionPreview(job: Job): PositionDetail[] {
  return jobPositionNames(job).slice(0, 4)
}

function positionCount(job: Job): number {
  return jobPositionNames(job).length
}

const todayEvents = computed(() => events.value.filter((e) => {
  if (!e.start_time) return false
  const d = new Date(e.start_time)
  const now = new Date()
  return d.toDateString() === now.toDateString()
}))

onMounted(() => {
  loadJobs()
  loadEvents()
  loadStats()
  loadSources()
})
</script>

<template>
  <div class="app">
    <!-- 顶部栏 -->
    <header class="header">
      <div class="logo">JobRadar <span class="subtitle">就业情报助手</span></div>
      <div class="search-box">
        <el-input
          v-model="search"
          placeholder="搜索：华为 / AI / 算法 / 深圳 / 通信 / 2027"
          clearable
          @keyup.enter="onSearch"
          @input="onSearchInput"
          @clear="onSearch"
        >
          <template #prefix>🔍</template>
        </el-input>
      </div>
      <el-select
        v-model="sort"
        class="sort-select"
        placeholder="排序方式"
        @change="onSortChange"
      >
        <el-option
          v-for="item in sortOptions"
          :key="item.value"
          :label="item.label"
          :value="item.value"
        />
      </el-select>
      <el-button type="primary" :loading="crawling" @click="onCrawl">手动抓取</el-button>
    </header>

    <!-- 统计栏 -->
    <div v-if="stats" class="stats-bar">
      <span class="stat">今日新增 <b>{{ stats.today_jobs }}</b></span>
      <span class="stat">今日宣讲会 <b>{{ stats.today_events }}</b></span>
      <span class="stat">总宣讲会 <b>{{ stats.total_events }}</b></span>
      <span class="stat">高匹配 <b>{{ stats.high_match }}</b></span>
      <span class="stat">收藏 <b>{{ stats.favorite }}</b></span>
      <span class="stat">未读 <b>{{ stats.unread }}</b></span>
      <span class="stat">总岗位 <b>{{ stats.total_jobs }}</b></span>
    </div>

    <div class="body">
      <!-- 侧边栏 -->
      <aside class="sidebar">
        <div class="sidebar-tabs">
          <el-button
            :type="activeTab === 'jobs' ? 'primary' : 'default'"
            size="small"
            @click="activeTab = 'jobs'"
          >岗位</el-button>
          <el-button
            :type="activeTab === 'events' ? 'primary' : 'default'"
            size="small"
            @click="activeTab = 'events'"
          >宣讲会</el-button>
        </div>

        <template v-if="activeTab === 'jobs'">
          <div
            v-for="f in filters"
            :key="f.key"
            class="filter-item"
            :class="{ active: currentFilter === f.key }"
            @click="selectFilter(f.key)"
          >
            {{ f.label }}
          </div>
        </template>

        <template v-else>
          <div class="filter-label">时间范围</div>
          <div
            v-for="r in [
              { key: 'today', label: '今天' },
              { key: 'tomorrow', label: '明天' },
              { key: 'week', label: '未来7天' },
              { key: 'month', label: '未来30天' },
              { key: '', label: '全部' },
            ]"
            :key="r.key"
            class="filter-item"
            :class="{ active: eventRange === r.key }"
            @click="eventRange = r.key; loadEvents()"
          >
            {{ r.label }}
          </div>
        </template>
      </aside>

      <!-- 主内容 -->
      <main class="main">
        <!-- 岗位列表 -->
        <template v-if="activeTab === 'jobs'">
          <div v-loading="loading" class="job-list">
            <div v-for="job in jobs" :key="job.id" class="job-card" @click="openDetail(job)">
              <div class="job-card-header">
                <div class="job-title-wrap">
                  <span class="job-title">
                  <span v-if="!job.is_read" class="unread-dot"></span>
                  {{ displayJobTitle(job) }}
                  </span>
                  <span v-if="sourceName(job.source_id)" class="source-name">{{ sourceName(job.source_id) }}</span>
                </div>
                <div class="job-card-tags">
                  <el-tag :type="typeColor(job.type)" size="small">{{ job.type }}</el-tag>
                  <el-tag v-if="job.match_score >= 70" type="danger" size="small" effect="plain">高匹配</el-tag>
                </div>
              </div>
              <div class="job-meta">
                <span v-if="job.locations.length" class="meta">📍 {{ job.locations.join(' · ') }}</span>
                <span v-if="job.degree.length" class="meta">{{ job.degree.join(' · ') }}</span>
                <span v-if="job.deadline" class="meta deadline">截止 {{ formatDate(job.deadline) }}</span>
              </div>
              <div v-if="positionCount(job)" class="position-preview">
                <span class="position-preview-label">岗位</span>
                <el-tag
                  v-for="p in jobPositionPreview(job)"
                  :key="p.name"
                  size="small"
                  effect="plain"
                >{{ p.name }}</el-tag>
                <span v-if="positionCount(job) > 4" class="more-positions">+{{ positionCount(job) - 4 }}</span>
              </div>
              <div class="job-footer">
                <div class="tags">
                  <el-tag v-for="c in job.category" :key="c" size="small" effect="plain">{{ c }}</el-tag>
                </div>
                <div class="actions">
                  <span v-if="job.match_score > 0" class="score" :class="{ high: job.match_score >= 70 }">
                    {{ job.match_score }}分
                  </span>
                  <el-button
                    size="small"
                    text
                    :type="job.is_favorite ? 'warning' : 'default'"
                    @click.stop="onToggleFavorite(job)"
                  >{{ job.is_favorite ? '★ 已收藏' : '☆ 收藏' }}</el-button>
                </div>
              </div>
            </div>
            <el-empty v-if="!loading && jobs.length === 0" description="暂无数据，点击「手动抓取」试试" />
          </div>

          <div class="pagination">
            <el-pagination
              v-model:current-page="page"
              :page-size="pageSize"
              :total="total"
              layout="prev, pager, next, total"
              @current-change="loadJobs"
            />
          </div>
        </template>

        <!-- 宣讲会列表 -->
        <template v-else>
          <div class="event-list">
            <el-empty v-if="events.length === 0" description="暂无宣讲会" />
            <div v-for="e in events" :key="e.id" class="event-card">
              <div class="event-date">
                <div class="day">{{ eventDay(e) }}</div>
                <div class="time">{{ formatTime(e.start_time) }}</div>
              </div>
              <div class="event-info">
                <div class="event-title">{{ e.company }} · {{ e.title }}</div>
                <div class="event-meta">
                  <el-tag size="small" :type="e.online ? 'success' : 'primary'">{{ e.event_type }}</el-tag>
                  <span class="meta">📍 {{ e.location }}</span>
                </div>
              </div>
              <div class="event-actions">
                <el-button size="small" @click="openUrl(e.registration_url)">报名</el-button>
                <el-button size="small" text @click="downloadIcs(e.id)">加入日历</el-button>
              </div>
            </div>
          </div>
        </template>
      </main>
    </div>

    <!-- 详情抽屉 -->
    <el-drawer v-model="detailVisible" size="45%" title="岗位详情">
      <template v-if="detailJob">
        <h2 class="detail-title">{{ displayJobTitle(detailJob) }}</h2>
        <div class="detail-tags">
          <el-tag :type="typeColor(detailJob.type)">{{ detailJob.type }}</el-tag>
          <el-tag v-for="c in detailJob.category" :key="c" type="info" effect="plain">{{ c }}</el-tag>
          <el-tag v-if="sourceName(detailJob.source_id)" effect="plain">{{ sourceName(detailJob.source_id) }}</el-tag>
        </div>
        <el-descriptions :column="2" border class="detail-desc">
          <el-descriptions-item label="类型">{{ detailJob.type }}</el-descriptions-item>
          <el-descriptions-item label="匹配度">{{ detailJob.match_score }}分</el-descriptions-item>
          <el-descriptions-item label="地点">{{ detailJob.locations.join('、') || '—' }}</el-descriptions-item>
          <el-descriptions-item label="学历">{{ detailJob.degree.join('、') || '—' }}</el-descriptions-item>
          <el-descriptions-item label="专业">{{ detailJob.majors.join('、') || '—' }}</el-descriptions-item>
          <el-descriptions-item label="薪资">{{ detailJob.salary || '—' }}</el-descriptions-item>
          <el-descriptions-item label="发布时间">{{ formatDate(detailJob.publish_time) }}</el-descriptions-item>
          <el-descriptions-item label="截止时间">{{ formatDate(detailJob.deadline) }}</el-descriptions-item>
        </el-descriptions>

        <div v-if="positionDetails(detailJob).length" class="section">
          <div class="section-title">职位列表 <span class="section-count">{{ positionDetails(detailJob).length }} 个岗位</span></div>
          <div class="position-detail-list">
            <div v-for="(p, index) in positionDetails(detailJob)" :key="`${p.name}-${p.url}-${index}`" class="position-detail-card">
              <div class="position-detail-head">
                <span class="position-detail-name">{{ p.name }}</span>
                <el-button v-if="p.url" size="small" text type="primary" @click="openUrl(p.url)">查看</el-button>
              </div>
              <div class="position-detail-meta">
                <span v-if="p.salary">{{ p.salary }}</span>
                <span v-if="p.location">📍 {{ p.location }}</span>
                <span v-if="p.type">{{ p.type }}</span>
                <span v-if="p.degree">{{ p.degree }}</span>
                <span v-if="p.major">{{ p.major }}</span>
                <span v-if="p.batch">{{ p.batch }}</span>
                <span v-if="p.industry">{{ p.industry }}</span>
                <span v-if="p.nature">{{ p.nature }}</span>
              </div>
            </div>
          </div>
        </div>
        <div v-else-if="detailJob.position.length" class="section">
          <div class="section-title">职位列表</div>
          <div class="detail-tags">
            <el-tag v-for="p in detailJob.position" :key="p">{{ p }}</el-tag>
          </div>
        </div>

        <div v-if="detailJob.match_reasons.length" class="match-reasons">
          <div class="section-title">匹配原因</div>
          <el-tag v-for="r in detailJob.match_reasons" :key="r" type="success" effect="plain">{{ r }}</el-tag>
        </div>

        <div class="section">
          <div class="section-title">职位描述</div>
          <p class="description">{{ detailJob.description || '暂无描述' }}</p>
        </div>

        <div v-if="detailJob.requirements.length" class="section">
          <div class="section-title">任职要求</div>
          <ul>
            <li v-for="r in detailJob.requirements" :key="r">{{ r }}</li>
          </ul>
        </div>

        <div class="detail-actions">
          <el-button v-if="detailJob.original_url" type="primary" @click="openUrl(detailJob.original_url)">查看原文</el-button>
          <el-button v-if="detailJob.application_url && detailJob.application_url !== detailJob.original_url" @click="openUrl(detailJob.application_url)">网申/投递</el-button>
          <el-button @click="onToggleFavorite(detailJob)">
            {{ detailJob.is_favorite ? '取消收藏' : '收藏' }}
          </el-button>
          <el-button v-if="!detailJob.is_read" @click="onMarkRead(detailJob)">标记已读</el-button>
        </div>

        <div v-if="detailJob.duplicate_count > 1" class="dup-hint">
          🔗 发现 {{ detailJob.duplicate_count }} 个来源
        </div>
        <div v-if="positionDetails(detailJob).some((p) => p.url)" class="link-hint">
          提示：点击职位右侧「查看」可打开职位详情页
        </div>
      </template>
    </el-drawer>
  </div>
</template>

<style>
* { box-sizing: border-box; }
body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', sans-serif; background: #f5f7fa; }
</style>

<style scoped>
.app { display: flex; flex-direction: column; height: 100vh; }

.header {
  display: flex; align-items: center; gap: 16px;
  padding: 12px 20px; background: #fff; border-bottom: 1px solid #e4e7ed;
}
.logo { font-size: 20px; font-weight: 700; color: #409eff; white-space: nowrap; }
.logo .subtitle { font-size: 13px; font-weight: 400; color: #909399; margin-left: 6px; }
.search-box { flex: 1; max-width: 520px; }
.sort-select { width: 140px; flex-shrink: 0; }

.stats-bar {
  display: flex; gap: 24px; padding: 10px 20px; background: #fff;
  border-bottom: 1px solid #e4e7ed; font-size: 14px; color: #606266; flex-wrap: wrap;
}
.stat b { color: #409eff; margin-left: 2px; }

.body { display: flex; flex: 1; overflow: hidden; }

.sidebar {
  width: 160px; background: #fff; border-right: 1px solid #e4e7ed;
  padding: 12px 0; overflow-y: auto; flex-shrink: 0;
}
.sidebar-tabs { display: flex; gap: 6px; padding: 0 12px 12px; }
.filter-item {
  padding: 10px 20px; cursor: pointer; font-size: 14px; color: #606266;
  border-left: 3px solid transparent;
}
.filter-item:hover { background: #f5f7fa; }
.filter-item.active { color: #409eff; font-weight: 600; border-left-color: #409eff; background: #ecf5ff; }
.filter-label { padding: 8px 20px; font-size: 12px; color: #909399; }

.main { flex: 1; overflow-y: auto; padding: 16px 20px; }

.job-list { display: flex; flex-direction: column; gap: 12px; min-height: 200px; }
.job-card {
  background: #fff; border: 1px solid #e4e7ed; border-radius: 8px;
  padding: 14px 16px; cursor: pointer; transition: box-shadow .2s;
}
.job-card:hover { box-shadow: 0 2px 12px rgba(0,0,0,.08); }
.job-card-header { display: flex; justify-content: space-between; align-items: center; }
.job-title-wrap { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.job-title { font-size: 16px; font-weight: 600; color: #303133; display: flex; align-items: center; gap: 6px; }
.source-name { font-size: 12px; color: #a8abb2; }
.job-card-tags { display: flex; align-items: center; gap: 6px; flex-shrink: 0; }
.unread-dot { width: 8px; height: 8px; background: #f56c6c; border-radius: 50%; display: inline-block; }
.job-meta { display: flex; gap: 16px; margin-top: 8px; font-size: 13px; color: #909399; flex-wrap: wrap; }
.job-meta .deadline { color: #e6a23c; }
.position-preview { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-top: 10px; padding-top: 8px; border-top: 1px dashed #f0f0f0; }
.position-preview-label { font-size: 12px; color: #909399; }
.more-positions { font-size: 12px; color: #409eff; }
.job-footer { display: flex; justify-content: space-between; align-items: center; margin-top: 10px; }
.tags { display: flex; gap: 6px; flex-wrap: wrap; }
.actions { display: flex; align-items: center; gap: 8px; }
.score { font-weight: 700; color: #909399; }
.score.high { color: #f56c6c; font-size: 15px; }

.pagination { display: flex; justify-content: center; margin-top: 16px; }

.event-list { display: flex; flex-direction: column; gap: 12px; }
.event-card {
  display: flex; align-items: center; gap: 16px; background: #fff;
  border: 1px solid #e4e7ed; border-radius: 8px; padding: 14px 16px;
}
.event-date { text-align: center; min-width: 70px; border-right: 1px solid #e4e7ed; padding-right: 12px; }
.event-date .day { font-size: 15px; font-weight: 700; color: #409eff; }
.event-date .time { font-size: 13px; color: #606266; margin-top: 2px; }
.event-info { flex: 1; }
.event-title { font-size: 15px; font-weight: 600; color: #303133; }
.event-meta { display: flex; align-items: center; gap: 12px; margin-top: 6px; font-size: 13px; color: #909399; }
.event-actions { display: flex; gap: 8px; }

.detail-tags { display: flex; gap: 8px; flex-wrap: wrap; margin: 8px 0 16px; }
.detail-title { margin: 0 0 8px; }
.detail-desc { margin-bottom: 16px; }
.section { margin-top: 16px; }
.section-title { font-weight: 600; margin-bottom: 8px; color: #303133; }
.section-count { font-size: 12px; color: #909399; font-weight: 400; margin-left: 6px; }
.position-detail-list { display: flex; flex-direction: column; gap: 8px; }
.position-detail-card { border: 1px solid #ebeef5; border-radius: 6px; padding: 10px 12px; background: #fafcff; }
.position-detail-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.position-detail-name { font-weight: 600; color: #303133; }
.position-detail-meta { display: flex; flex-wrap: wrap; gap: 4px 14px; margin-top: 6px; font-size: 13px; color: #909399; }
.description { color: #606266; line-height: 1.7; white-space: pre-wrap; }
.match-reasons { margin-top: 12px; display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
.detail-actions { margin-top: 24px; display: flex; gap: 12px; }
.dup-hint { margin-top: 16px; color: #e6a23c; font-size: 13px; }
.link-hint { margin-top: 8px; color: #a8abb2; font-size: 12px; }

@media (max-width: 760px) {
  .header { flex-wrap: wrap; }
  .search-box { order: 3; max-width: none; flex-basis: 100%; }
  .sidebar { width: 120px; }
  .main { padding: 12px; }
  .job-card-header { flex-direction: column; align-items: flex-start; gap: 8px; }
}
</style>
