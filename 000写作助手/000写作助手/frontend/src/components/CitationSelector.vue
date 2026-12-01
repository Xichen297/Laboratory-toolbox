<script setup lang="ts">
import { ref, watch } from 'vue'
import { citationKey, displayAuthors, searchPapers, yearOf, type Paper } from '@/api/papers'

const props = defineProps<{
  position: { x: number; y: number }
  keyword: string
}>()

const emit = defineEmits<{
  (e: 'select', paper: Paper): void
}>()

const results = ref<Paper[]>([])
const loading = ref(false)

let searchTimer: ReturnType<typeof setTimeout> | undefined

watch(
  () => props.keyword,
  () => {
    clearTimeout(searchTimer)
    loading.value = true
    searchTimer = setTimeout(async () => {
      try {
        const data = await searchPapers({ q: props.keyword.trim() || undefined, per_page: 10 })
        results.value = data.papers
      } catch {
        results.value = []
      } finally {
        loading.value = false
      }
    }, 200)
  },
  { immediate: true },
)
</script>

<template>
  <div
    class="citation-popup"
    :style="{ left: `${position.x}px`, top: `${position.y}px` }"
    @mousedown.prevent
  >
    <div class="citation-popup-title">插入引用</div>
    <ul class="citation-list">
      <li v-if="loading" class="citation-empty">搜索中…</li>
      <template v-else>
        <li
          v-for="p in results"
          :key="p.id"
          class="citation-item"
          @click="emit('select', p)"
        >
          <div class="citation-item-title">{{ p.title }}</div>
          <div class="citation-item-meta">{{ displayAuthors(p) }} · {{ yearOf(p) }} · [@{{ citationKey(p) }}]</div>
        </li>
        <li v-if="results.length === 0" class="citation-empty">未找到匹配文献</li>
      </template>
    </ul>
  </div>
</template>

<style scoped>
.citation-popup {
  position: fixed;
  z-index: 1000;
  width: 300px;
  max-height: 280px;
  display: flex;
  flex-direction: column;
  background: var(--bg-popup);
  border: 1px solid var(--border-color);
  border-radius: 8px;
  box-shadow: 0 8px 24px var(--shadow-popup);
  overflow: hidden;
}

.citation-popup-title {
  flex: none;
  padding: 8px 12px;
  font-size: 11px;
  letter-spacing: 0.5px;
  color: var(--text-secondary);
  border-bottom: 1px solid var(--border-color);
  user-select: none;
}

.citation-list {
  margin: 0;
  padding: 4px;
  list-style: none;
  overflow-y: auto;
}

.citation-item {
  padding: 8px 10px;
  border-radius: 6px;
  cursor: pointer;
}

.citation-item:hover {
  background: var(--bg-hover);
}

.citation-item-title {
  font-size: 13px;
  color: var(--text-primary);
}

.citation-item-meta {
  margin-top: 2px;
  font-size: 11px;
  color: var(--text-secondary);
}

.citation-empty {
  padding: 12px;
  text-align: center;
  color: var(--text-secondary);
  font-size: 12px;
}
</style>
