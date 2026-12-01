<script setup>
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'

const stages = ['待投', '已投', '测评', 'AI面', '笔试', '面试', 'Offer', '已挂']
const statusColors = {
  待投: '#94a3b8',
  已投: '#3b82f6',
  测评: '#8b5cf6',
  AI面: '#a855f7',
  笔试: '#f59e0b',
  面试: '#14b8a6',
  Offer: '#22c55e',
  已挂: '#ef4444'
}

const applications = ref([])
const config = reactive({ markdown_path: '', exists: false })
const pathInput = ref('')
const picking = ref(false)
const now = ref(new Date())
const loading = ref(false)
const saving = ref(false)
const message = ref('')
const messageType = ref('info')
const search = ref('')
const viewMode = ref('timeline')
const showEditor = ref(false)
const editingId = ref('')
const draggingId = ref('')
const connected = ref(false)

const emptyForm = {
  company: '',
  position: '',
  status: '待投',
  apply_date: '',
  url: '',
  notes: '',
  deadline: '',
  completed: false
}
const form = reactive({ ...emptyForm })

const filteredApplications = computed(() => {
  const keyword = search.value.trim().toLowerCase()
  if (!keyword) return applications.value
  return applications.value.filter(item =>
    [item.company, item.position, item.notes].join(' ').toLowerCase().includes(keyword)
  )
})

function deadlineSortKey(item) {
  return item.deadline || '9999-12-31T23:59:59'
}

const grouped = computed(() => Object.fromEntries(
  stages.map(stage => [
    stage,
    filteredApplications.value
      .filter(item => item.status === stage)
      .sort((a, b) => deadlineSortKey(a).localeCompare(deadlineSortKey(b)))
  ])
))

const counts = computed(() => Object.fromEntries(
  stages.map(stage => [stage, applications.value.filter(item => item.status === stage).length])
))

const timelineGroups = computed(() => {
  const entries = filteredApplications.value.filter(item => item.deadline || item.completed || item.notes)
  const dated = entries.filter(item => item.deadline).sort((a, b) => a.deadline.localeCompare(b.deadline))
  const undated = entries.filter(item => !item.deadline)
  const groups = []

  for (const item of dated) {
    const key = item.deadline.slice(0, 10)
    const group = groups.find(entry => entry.key === key)
    if (group) {
      group.items.push(item)
    } else {
      groups.push({ key, label: formatDateLabel(key), items: [item] })
    }
  }

  if (undated.length) {
    groups.push({ key: 'undated', label: '待定', items: undated })
  }
  return groups
})

const ganttItems = computed(() => {
  const items = filteredApplications.value
    .filter(item => item.deadline)
    .sort((a, b) => a.deadline.localeCompare(b.deadline))
  if (!items.length) return []

  const deadlines = items.map(item => new Date(item.deadline).getTime())
  const chartStart = Math.min(...deadlines)
  const chartEnd = Math.max(...deadlines, now.value.getTime())
  const chartSpan = Math.max(chartEnd - chartStart, 1)

  return items.map((item, index) => {
    const deadline = deadlines[index]
    const applyTime = item.apply_date ? new Date(item.apply_date).getTime() : NaN
    const barStart = Number.isNaN(applyTime)
      ? (deadline > now.value.getTime() ? Math.max(chartStart, now.value.getTime()) : chartStart)
      : applyTime
    const left = Math.min(100, Math.max(0, ((barStart - chartStart) / chartSpan) * 100))
    const width = Math.max(1.2, Math.min(100 - left, ((deadline - barStart) / chartSpan) * 100))
    return { ...item, left, width }
  })
})

const ganttAxis = computed(() => {
  if (!ganttItems.value.length) return []
  const deadlines = ganttItems.value.map(item => new Date(item.deadline).getTime())
  const chartStart = Math.min(...deadlines)
  const chartEnd = Math.max(...deadlines, now.value.getTime())
  const chartSpan = Math.max(chartEnd - chartStart, 1)
  const positions = new Set([chartStart, now.value.getTime(), chartEnd])
  for (let index = 1; index < 4; index += 1) {
    positions.add(chartStart + chartSpan * (index / 4))
  }
  return [...positions]
    .sort((a, b) => a - b)
    .map(value => ({
      label: new Date(value).toLocaleDateString('zh-CN', { month: 'numeric', day: 'numeric' }),
      position: Math.min(100, Math.max(0, ((value - chartStart) / chartSpan) * 100))
    }))
})

const ganttTodayPosition = computed(() => {
  if (!ganttItems.value.length) return null
  const deadlines = ganttItems.value.map(item => new Date(item.deadline).getTime())
  const chartStart = Math.min(...deadlines)
  const chartEnd = Math.max(...deadlines, now.value.getTime())
  const chartSpan = Math.max(chartEnd - chartStart, 1)
  return Math.min(100, Math.max(0, ((now.value.getTime() - chartStart) / chartSpan) * 100))
})

const editorTitle = computed(() => editingId.value ? '编辑投递' : '新增投递')

function formatDateLabel(value) {
  const date = new Date(`${value}T00:00:00`)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleDateString('zh-CN', { month: 'long', day: 'numeric', weekday: 'long' })
}

function formatTime(value) {
  if (!value) return '待定'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false
  })
}

function formatDateTime(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false
  })
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { 'Content-Type': 'application/json' },
    ...options
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.error || `请求失败（${response.status}）`)
  return data
}

function notify(text, type = 'info') {
  message.value = text
  messageType.value = type
  if (text) setTimeout(() => { if (message.value === text) message.value = '' }, 3000)
}

async function load(silent = false) {
  if (!silent) loading.value = true
  try {
    applications.value = await api('/api/applications')
  } catch (error) {
    notify(error.message, 'error')
  } finally {
    loading.value = false
  }
}

async function loadConfig() {
  try {
    const data = await api('/api/config')
    Object.assign(config, data)
    pathInput.value = data.markdown_path
    await load()
  } catch (error) {
    notify(error.message, 'error')
    await load(true)
  }
}

async function chooseMarkdown() {
  if (picking.value) return
  picking.value = true
  try {
    const data = await api('/api/select-markdown', { method: 'POST' })
    if (data.cancelled) return
    Object.assign(config, data)
    pathInput.value = data.markdown_path
    await load()
    notify('Markdown 已切换', 'success')
  } catch (error) {
    notify(error.message, 'error')
  } finally {
    picking.value = false
  }
}

async function saveMarkdownPath() {
  saving.value = true
  try {
    const data = await api('/api/config', {
      method: 'POST',
      body: JSON.stringify({ markdown_path: pathInput.value })
    })
    Object.assign(config, data)
    await load()
    notify('Markdown 路径已保存', 'success')
  } catch (error) {
    notify(error.message, 'error')
  } finally {
    saving.value = false
  }
}

function openEditor(item = null) {
  editingId.value = item?.id || ''
  Object.assign(form, emptyForm, item || {})
  showEditor.value = true
}

function closeEditor() {
  showEditor.value = false
  Object.assign(form, emptyForm)
  editingId.value = ''
}

async function saveApplication() {
  if (!form.company.trim()) {
    notify('公司名称不能为空', 'error')
    return
  }
  saving.value = true
  try {
    if (editingId.value) {
      await api(`/api/applications/${editingId.value}`, {
        method: 'PUT',
        body: JSON.stringify(form)
      })
    } else {
      await api('/api/applications', { method: 'POST', body: JSON.stringify(form) })
    }
    closeEditor()
    await load()
    notify('已同步到 Markdown', 'success')
  } catch (error) {
    notify(error.message, 'error')
  } finally {
    saving.value = false
  }
}

async function moveApplication(item, status) {
  if (!item || (item.status === status && item.completed === item.completed)) return
  try {
    await api(`/api/applications/${item.id}`, {
      method: 'PUT',
      body: JSON.stringify({ ...item, status, completed: item.completed })
    })
    await load()
  } catch (error) {
    notify(error.message, 'error')
  }
}

async function toggleCompleted(item) {
  const updated = { ...item, completed: !item.completed }
  try {
    await api(`/api/applications/${item.id}`, {
      method: 'PUT',
      body: JSON.stringify(updated)
    })
    await load()
  } catch (error) {
    notify(error.message, 'error')
    await load(true)
  }
}

async function removeApplication(item) {
  if (!window.confirm(`确定删除「${item.company}」吗？`)) return
  try {
    await api(`/api/applications/${item.id}`, { method: 'DELETE' })
    await load()
    notify('已删除', 'success')
  } catch (error) {
    notify(error.message, 'error')
  }
}

function onDragStart(item) {
  draggingId.value = item.id
}

function onDrop(stage) {
  const item = applications.value.find(entry => entry.id === draggingId.value)
  moveApplication(item, stage)
  draggingId.value = ''
}

function connectEvents() {
  const source = new EventSource('/api/events')
  source.addEventListener('markdown-changed', () => load(true))
  source.onopen = () => { connected.value = true }
  source.onerror = () => { connected.value = false }
}

onMounted(async () => {
  await loadConfig()
  connectEvents()
  window.setInterval(() => { now.value = new Date() }, 30000)
})
onUnmounted(() => { window.removeEventListener('keydown', handleKeydown) })

function handleKeydown(event) {
  if (event.key === 'Escape') closeEditor()
}
window.addEventListener('keydown', handleKeydown)
</script>

<template>
  <div class="app">
    <header class="topbar">
      <div>
        <h1>秋招进程管理</h1>
        <p>{{ config.exists ? 'Markdown 实时同步已就绪' : 'Markdown 文件未找到' }}</p>
      </div>
      <div class="top-actions">
        <span class="live-dot" :class="{ on: connected }"></span>
        <span>{{ connected ? '自动同步' : '离线' }}</span>
        <button @click="openEditor()">新增投递</button>
      </div>
    </header>

    <section class="toolbar">
      <div class="view-switch">
        <button :class="{ active: viewMode === 'timeline' }" @click="viewMode = 'timeline'">时间线</button>
        <button :class="{ active: viewMode === 'board' }" @click="viewMode = 'board'">看板</button>
      </div>
      <input v-model="search" class="search" type="search" placeholder="搜索公司、岗位或备注" />
      <input v-model="pathInput" class="path" type="text" placeholder="Markdown 文件路径" @keyup.enter="saveMarkdownPath" />
      <button class="ghost" :disabled="picking" @click="chooseMarkdown">{{ picking ? '选择中...' : '浏览...' }}</button>
      <button class="ghost" :disabled="saving" @click="saveMarkdownPath">保存路径</button>
      <button class="ghost" :disabled="loading" @click="load()">刷新</button>
    </section>

    <section class="summary">
      <div v-for="stage in stages" :key="stage" class="summary-card">
        <i :style="{ background: statusColors[stage] }"></i>
        <strong>{{ counts[stage] }}</strong>
        <span>{{ stage }}</span>
      </div>
    </section>

    <main v-if="viewMode === 'timeline'" class="timeline">
      <section class="gantt">
        <header>
          <h2>甘特总览</h2>
          <span>按截止时间排序 · {{ ganttItems.length }} 项</span>
        </header>
        <div v-if="ganttItems.length" class="gantt-body">
          <div class="gantt-labels">
            <div class="gantt-axis-spacer"></div>
            <div v-for="item in ganttItems" :key="`label-${item.id}`" class="gantt-label">
              <strong>{{ item.company }}</strong>
              <span>{{ formatDateTime(item.deadline) }}</span>
            </div>
          </div>
          <div class="gantt-chart">
            <div class="gantt-axis">
              <span
                v-for="(tick, index) in ganttAxis"
                :key="`tick-${index}`"
                :style="{ left: `${tick.position}%` }"
            >{{ tick.label }}</span>
            </div>
            <div class="gantt-lanes">
              <div
                v-if="ganttTodayPosition !== null"
                class="gantt-today"
                :style="{ left: `${ganttTodayPosition}%` }"
              ><em>今天</em></div>
              <div v-for="item in ganttItems" :key="item.id" class="gantt-row">
                <span
                  class="gantt-bar"
                  :class="{ done: item.completed }"
                  :style="{
                    left: `${item.left}%`,
                    width: `${item.width}%`,
                    background: statusColors[item.status]
                  }"
                ></span>
              </div>
            </div>
          </div>
        </div>
        <p v-else class="empty">暂无截止时间</p>
      </section>

      <section v-for="group in timelineGroups" :key="group.key" class="timeline-day">
        <header>
          <h2>{{ group.label }}</h2>
          <span>{{ group.items.length }} 项</span>
        </header>
        <div class="timeline-items">
          <article
            v-for="item in group.items"
            :key="item.id"
            class="timeline-card"
            :class="{ done: item.completed }"
          >
            <div class="timeline-rail">
              <i :style="{ background: statusColors[item.status] }"></i>
              <strong>{{ formatTime(item.deadline) }}</strong>
            </div>
            <div class="timeline-body">
              <div class="card-title">
                <strong>{{ item.company }}</strong>
                <span class="status-chip" :style="{ color: statusColors[item.status] }">
                  {{ item.completed ? '已完成' : '待完成' }}
                </span>
                <a v-if="item.url" :href="item.url" target="_blank" rel="noopener">↗</a>
              </div>
              <p v-if="item.position">{{ item.position }}</p>
              <p v-if="item.notes" class="notes">{{ item.notes }}</p>
              <div class="card-actions">
                <select v-model="item.status" @change="moveApplication(item, item.status)">
                  <option v-for="option in stages" :key="option" :value="option">{{ option }}</option>
                </select>
                <button class="small" @click="toggleCompleted(item)">
                  {{ item.completed ? '取消完成' : '标记完成' }}
                </button>
                <button class="small" @click="openEditor(item)">编辑</button>
                <button class="small danger" @click="removeApplication(item)">删除</button>
              </div>
            </div>
          </article>
        </div>
      </section>
    </main>

    <main v-else class="board">
      <section
        v-for="stage in stages"
        :key="stage"
        class="column"
        @dragover.prevent
        @drop.prevent="onDrop(stage)"
      >
        <header>
          <i :style="{ background: statusColors[stage] }"></i>
          <h2>{{ stage }}</h2>
          <span>{{ grouped[stage].length }}</span>
        </header>
        <div class="cards">
          <article
            v-for="item in grouped[stage]"
            :key="item.id"
            class="card"
            draggable="true"
            @dragstart="onDragStart(item)"
          >
            <div class="card-title">
              <strong>{{ item.company }}</strong>
              <a v-if="item.url" :href="item.url" target="_blank" rel="noopener">↗</a>
            </div>
            <p v-if="item.position">{{ item.position }}</p>
            <p v-if="item.apply_date" class="muted">投递：{{ item.apply_date }}</p>
            <p v-if="item.deadline" class="muted">截止：{{ formatDateTime(item.deadline) }}</p>
            <p v-if="item.notes" class="notes">{{ item.notes }}</p>
            <div class="card-actions">
              <select v-model="item.status" @change="moveApplication(item, item.status)">
                <option v-for="option in stages" :key="option" :value="option">{{ option }}</option>
              </select>
              <button class="small" @click="openEditor(item)">编辑</button>
              <button class="small danger" @click="removeApplication(item)">删除</button>
            </div>
          </article>
          <p v-if="!grouped[stage].length" class="empty">拖拽卡片到这里</p>
        </div>
      </section>
    </main>

    <div v-if="showEditor" class="modal-backdrop" @click.self="closeEditor">
      <form class="modal" @submit.prevent="saveApplication">
        <div class="modal-head">
          <h2>{{ editorTitle }}</h2>
          <button type="button" class="ghost" @click="closeEditor">×</button>
        </div>
        <label>公司 *<input v-model="form.company" required /></label>
        <label>岗位<input v-model="form.position" /></label>
        <label>状态
          <select v-model="form.status">
            <option v-for="stage in stages" :key="stage" :value="stage">{{ stage }}</option>
          </select>
        </label>
        <label>投递日期<input v-model="form.apply_date" type="date" /></label>
        <label>截止时间<input v-model="form.deadline" type="datetime-local" step="1" /></label>
        <label class="checkbox-label">
          <input v-model="form.completed" type="checkbox" />
          <span>已完成</span>
        </label>
        <label>链接<input v-model="form.url" type="url" placeholder="https://" /></label>
        <label>备注<textarea v-model="form.notes" rows="3"></textarea></label>
        <div class="modal-actions">
          <button type="button" class="ghost" @click="closeEditor">取消</button>
          <button type="submit" :disabled="saving">{{ saving ? '保存中...' : '保存' }}</button>
        </div>
      </form>
    </div>

    <transition name="toast">
      <div v-if="message" class="toast" :class="messageType">{{ message }}</div>
    </transition>
  </div>
</template>
