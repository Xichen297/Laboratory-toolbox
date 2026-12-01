<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { searchPapers } from '@/api/papers'

interface TagItem {
  name: string
  count: number
}

const tags = ref<TagItem[]>([])
const loading = ref(true)

/** 文献库不可用时的静态兜底标签 */
const FALLBACK_TAGS = ['UAV', 'Cell-Free MIMO', 'Deep Learning', 'Optimization']

onMounted(async () => {
  try {
    const data = await searchPapers({ per_page: 1 })
    tags.value = (data.categories ?? []).slice(0, 12)
  } catch {
    tags.value = []
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="knowledge-tags">
    <div v-if="loading" class="tags-empty">加载中…</div>
    <div v-else class="tags-wrap">
      <el-tag
        v-for="t in tags.length > 0 ? tags : FALLBACK_TAGS.map((name) => ({ name, count: 0 }))"
        :key="t.name"
        class="tag-item"
        size="small"
        effect="plain"
        round
      >
        {{ t.name.replace(/_/g, ' ') }}
        <span v-if="t.count > 0" class="tag-count">{{ t.count }}</span>
      </el-tag>
    </div>
  </div>
</template>

<style scoped>
.knowledge-tags {
  height: 100%;
  overflow-y: auto;
  padding: 14px;
}

.tags-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.tag-item {
  cursor: default;
  transition: border-color 0.15s, color 0.15s;
}

.tag-item:hover {
  border-color: var(--accent);
  color: var(--accent);
}

.tag-count {
  margin-left: 4px;
  font-size: 11px;
  opacity: 0.7;
}

.tags-empty {
  text-align: center;
  color: var(--text-secondary);
  font-size: 12px;
  padding: 24px 0;
}
</style>
