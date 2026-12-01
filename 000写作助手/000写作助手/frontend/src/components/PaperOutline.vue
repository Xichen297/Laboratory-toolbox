<script setup lang="ts">
import { computed, ref } from 'vue'
import { ArrowRight } from '@element-plus/icons-vue'
import { useWorkspaceStore } from '@/stores/workspace'

const store = useWorkspaceStore()

/** 已折叠的章节下标（按大纲下标记忆） */
const collapsed = ref<Set<number>>(new Set())

function toggle(i: number) {
  const next = new Set(collapsed.value)
  if (next.has(i)) next.delete(i)
  else next.add(i)
  collapsed.value = next
}

function isCollapsed(i: number) {
  return collapsed.value.has(i)
}

/** 是否存在子标题（下一项层级更深） */
function hasChildren(i: number): boolean {
  const items = store.outline
  return i + 1 < items.length && items[i + 1].level > items[i].level
}

/** 可见章节：若任一上级被折叠则隐藏 */
const visibleItems = computed(() => {
  const items = store.outline
  return items
    .map((item, i) => ({ item, i }))
    .filter(({ item, i }) => {
      let level = item.level
      for (let j = i - 1; j >= 0; j--) {
        if (items[j].level < level) {
          if (collapsed.value.has(j)) return false
          level = items[j].level
          if (level === 1) break
        }
      }
      return true
    })
})

function collapseAll() {
  collapsed.value = new Set(store.outline.map((_, i) => i).filter((i) => hasChildren(i)))
}

function expandAll() {
  collapsed.value = new Set()
}
</script>

<template>
  <div class="paper-outline">
    <div v-if="store.outline.length > 0" class="outline-toolbar">
      <span class="outline-title">章节</span>
      <span class="outline-spacer"></span>
      <el-button size="small" link @click="collapseAll">全部折叠</el-button>
      <el-button size="small" link @click="expandAll">全部展开</el-button>
    </div>
    <ul class="outline-list">
      <li
        v-for="{ item, i } in visibleItems"
        :key="i"
        class="outline-item"
        :class="{ active: i === store.currentSectionIndex }"
        :style="{ paddingLeft: `${8 + (item.level - 1) * 16}px` }"
        :title="`${item.text}（第 ${item.line + 1} 行）`"
        @click="store.jumpTo(i)"
      >
        <span
          v-if="hasChildren(i)"
          class="outline-arrow"
          :class="{ open: !isCollapsed(i) }"
          title="折叠/展开"
          @click.stop="toggle(i)"
        >
          <el-icon :size="11"><ArrowRight /></el-icon>
        </span>
        <span v-else class="outline-arrow-placeholder"></span>
        <span class="outline-text">{{ item.text }}</span>
        <span class="outline-line">L{{ item.line + 1 }}</span>
      </li>
    </ul>
    <div v-if="store.outline.length === 0" class="outline-empty">暂无章节，请在编辑器中用 # 标题开始写作</div>
  </div>
</template>

<style scoped>
.paper-outline {
  height: 100%;
  overflow-y: auto;
  padding: 10px 0;
}

.outline-list {
  margin: 0;
  padding: 0;
  list-style: none;
}

.outline-item {
  height: 30px;
  display: flex;
  align-items: center;
  font-size: 13px;
  color: var(--text-secondary);
  cursor: pointer;
  border-left: 2px solid transparent;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  transition: color 0.15s, background 0.15s;
}

.outline-item:hover {
  color: var(--text-primary);
  background: var(--bg-hover);
}

.outline-item.active {
  color: var(--accent);
  border-left-color: var(--accent);
  background: var(--bg-hover);
  font-weight: 600;
}

.outline-toolbar {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 0 12px 6px;
}

.outline-title {
  font-size: 11px;
  color: var(--placeholder);
}

.outline-spacer {
  flex: 1;
}

.outline-arrow {
  flex: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 14px;
  height: 14px;
  margin-right: 2px;
  border-radius: 3px;
  color: var(--text-secondary);
  transition: transform 0.15s;
}

.outline-arrow.open {
  transform: rotate(90deg);
}

.outline-arrow:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.outline-arrow-placeholder {
  flex: none;
  width: 16px;
}

.outline-text {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.outline-line {
  flex: none;
  margin-left: 4px;
  margin-right: 6px;
  font-size: 10px;
  color: var(--placeholder);
  font-family: var(--editor-font);
}

.outline-empty {
  padding: 24px 16px;
  text-align: center;
  color: var(--text-secondary);
  font-size: 12px;
  line-height: 1.6;
}
</style>
