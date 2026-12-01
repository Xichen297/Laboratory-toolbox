<script setup lang="ts">
import { displayAuthors, yearOf, type Paper } from '@/api/papers'

defineProps<{ paper: Paper }>()

const emit = defineEmits<{
  (e: 'open', paper: Paper): void
  (e: 'view', paper: Paper): void
  (e: 'cite', paper: Paper): void
  (e: 'summarize', paper: Paper): void
}>()
</script>

<template>
  <div class="paper-card" title="点击跳转到论文页面" @click="emit('open', paper)">
    <div class="paper-title">{{ paper.title }}</div>
    <div class="paper-meta">{{ displayAuthors(paper) }} · {{ yearOf(paper) }}</div>
    <div v-if="paper.abstract" class="paper-abstract">{{ paper.abstract }}</div>
    <div class="paper-actions" @click.stop>
      <el-button size="small" text @click="emit('view', paper)">查看</el-button>
      <el-button size="small" type="primary" plain @click="emit('cite', paper)">引用</el-button>
      <el-button size="small" text @click="emit('summarize', paper)">总结</el-button>
    </div>
  </div>
</template>

<style scoped>
.paper-card {
  background: var(--bg-hover);
  border: 1px solid var(--border-color);
  border-radius: 8px;
  padding: 12px 14px;
  cursor: pointer;
  transition: border-color 0.15s;
}

.paper-card:hover {
  border-color: var(--accent);
}

.paper-title {
  font-size: 13px;
  line-height: 1.5;
  color: var(--text-primary);
}

.paper-meta {
  margin-top: 6px;
  font-size: 12px;
  color: var(--text-secondary);
}

.paper-abstract {
  margin-top: 8px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--text-secondary);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.paper-actions {
  margin-top: 8px;
  display: flex;
  gap: 4px;
}
</style>
