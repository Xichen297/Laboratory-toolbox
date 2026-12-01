<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  citationKey,
  displayAuthors,
  getPaper,
  LIT_FRONTEND_URL,
  searchPapers,
  yearOf,
  type CategoryTag,
  type Paper,
  type PaperDetail,
} from '@/api/papers'
import { useWorkspaceStore } from '@/stores/workspace'
import PaperCard from '@/components/PaperCard.vue'

const store = useWorkspaceStore()

const papers = ref<Paper[]>([])
const total = ref(0)
const keyword = ref('')
const category = ref('')
const categories = ref<CategoryTag[]>([])
const loading = ref(false)
const error = ref('')

const dialogVisible = ref(false)
const dialogPaper = ref<PaperDetail | null>(null)
const detailLoading = ref(false)

let searchTimer: ReturnType<typeof setTimeout> | undefined

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await searchPapers({
      q: keyword.value.trim() || undefined,
      category: category.value || undefined,
      sort: 'newest',
      per_page: 50,
    })
    papers.value = data.papers
    total.value = data.total
    if (data.categories && data.categories.length > 0) categories.value = data.categories
  } catch {
    papers.value = []
    total.value = 0
    error.value = '无法连接文献数据库，请确认文献管理助手已启动（后端端口 6173）'
  } finally {
    loading.value = false
  }
}

watch(keyword, () => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(load, 300)
})

onMounted(load)

/** 点击文献卡片：跳转到文献管理前端（000全栈开发学习/Front-end）的论文详情页 */
function onOpen(p: Paper) {
  window.open(`${LIT_FRONTEND_URL}/paper/${p.id}`, '_blank')
}

function onView(p: Paper) {
  dialogPaper.value = { ...p }
  dialogVisible.value = true
  detailLoading.value = true
  getPaper(p.id)
    .then((detail) => {
      dialogPaper.value = detail
    })
    .catch(() => {
      // 详情接口不可用时回退到列表数据
    })
    .finally(() => {
      detailLoading.value = false
    })
}

function onCite(p: Paper) {
  store.insertAtCaret(`[@${citationKey(p)}] `)
  ElMessage.success('引用插入成功')
}

function onSummarize(p: Paper) {
  store.requestAI(`请帮我总结这篇论文：${p.title}（${displayAuthors(p)}，${yearOf(p)}）`)
  ElMessage.info('已发送给 AI 助手')
}
</script>

<template>
  <div class="literature-panel">
    <div class="literature-search">
      <el-input v-model="keyword" placeholder="搜索标题 / 作者 / 摘要…" clearable size="small" />
    </div>
    <div class="literature-cats">
      <span class="cat-label">类型</span>
      <el-select
        v-model="category"
        class="cat-select"
        size="small"
        clearable
        placeholder="全部"
        @change="load"
      >
        <el-option label="全部" value="" />
        <el-option
          v-for="c in categories"
          :key="c.name"
          :label="`${c.name.replace(/_/g, ' ')}（${c.count}）`"
          :value="c.name"
        />
      </el-select>
    </div>
    <div class="literature-list">
      <div v-if="loading" class="literature-empty">加载中…</div>
      <div v-else-if="error" class="literature-empty">
        <div class="literature-error-text">{{ error }}</div>
        <el-button size="small" @click="load">重试</el-button>
      </div>
      <template v-else>
        <PaperCard
          v-for="p in papers"
          :key="p.id"
          :paper="p"
          @open="onOpen"
          @view="onView"
          @cite="onCite"
          @summarize="onSummarize"
        />
        <div v-if="papers.length === 0" class="literature-empty">暂无文献</div>
      </template>
    </div>

    <el-dialog v-model="dialogVisible" :title="dialogPaper?.title ?? ''" width="640px">
      <div v-loading="detailLoading" class="paper-detail">
        <template v-if="dialogPaper">
          <div class="paper-detail-meta">
            {{ displayAuthors(dialogPaper) }} · {{ yearOf(dialogPaper) }}
            <span v-if="dialogPaper.keyword" class="paper-detail-keyword">{{ dialogPaper.keyword }}</span>
          </div>
          <p class="paper-detail-abstract">{{ dialogPaper.abstract || '（该论文暂无摘要）' }}</p>
          <div v-if="dialogPaper.arxiv_url || dialogPaper.pdf_url" class="paper-detail-links">
            <el-link v-if="dialogPaper.arxiv_url" :href="dialogPaper.arxiv_url" target="_blank" type="primary">arXiv 链接</el-link>
            <el-link v-if="dialogPaper.pdf_url" :href="dialogPaper.pdf_url" target="_blank" type="primary" class="paper-detail-link">PDF 下载</el-link>
          </div>
        </template>
      </div>
    </el-dialog>
  </div>
</template>

<style scoped>
.literature-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.literature-search {
  flex: none;
  padding: 10px 12px 8px;
  border-bottom: 1px solid var(--border-color);
}

.literature-cats {
  flex: none;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-bottom: 1px solid var(--border-color);
}

.cat-label {
  flex: none;
  font-size: 12px;
  color: var(--text-secondary);
}

.cat-select {
  flex: 1;
  min-width: 0;
}

.literature-list {
  flex: 1;
  overflow-y: auto;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.literature-empty {
  padding: 24px 12px;
  text-align: center;
  color: var(--text-secondary);
  font-size: 12px;
}

.literature-error-text {
  margin-bottom: 10px;
  line-height: 1.6;
}

.paper-detail-meta {
  font-size: 13px;
  color: var(--text-secondary);
  display: flex;
  align-items: center;
  gap: 10px;
}

.paper-detail-keyword {
  font-size: 11px;
  color: var(--accent);
  background: rgba(74, 158, 255, 0.15);
  border-radius: 8px;
  padding: 1px 8px;
}

.paper-detail-abstract {
  font-size: 13px;
  line-height: 1.8;
  color: var(--text-primary);
  margin: 12px 0;
}

.paper-detail-link {
  margin-left: 16px;
}
</style>
