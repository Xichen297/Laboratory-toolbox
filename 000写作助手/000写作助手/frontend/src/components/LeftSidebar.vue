<script setup lang="ts">
import { ref } from 'vue'
import { Document, Collection, PriceTag, FolderOpened, Setting } from '@element-plus/icons-vue'
import PaperOutline from '@/components/PaperOutline.vue'
import LiteraturePanel from '@/components/LiteraturePanel.vue'
import KnowledgeTags from '@/components/KnowledgeTags.vue'
import ProjectManager from '@/components/ProjectManager.vue'
import ThemeSelector from '@/components/ThemeSelector.vue'
import ResizeHandle from '@/components/ResizeHandle.vue'

type TabKey = 'outline' | 'library' | 'tags' | 'project' | 'settings'

const TABS: { key: TabKey; label: string; icon: typeof Document }[] = [
  { key: 'outline', label: '论文目录', icon: Document },
  { key: 'library', label: '我的文献库', icon: Collection },
  { key: 'tags', label: '知识标签', icon: PriceTag },
  { key: 'project', label: '本地工程', icon: FolderOpened },
  { key: 'settings', label: '设置', icon: Setting },
]

const activeTab = ref<TabKey>('outline')
const collapsed = ref(localStorage.getItem('ls-collapsed') === '1')
const contentWidth = ref(clamp(Number(localStorage.getItem('ls-width')) || 300))

function clamp(v: number, min = 200, max = 500): number {
  return Math.min(max, Math.max(min, v))
}

function onDockClick(key: TabKey) {
  if (activeTab.value === key) {
    collapsed.value = !collapsed.value
  } else {
    activeTab.value = key
    collapsed.value = false
  }
  localStorage.setItem('ls-collapsed', collapsed.value ? '1' : '0')
}

function onDrag(dx: number) {
  contentWidth.value = clamp(contentWidth.value + dx)
  localStorage.setItem('ls-width', String(contentWidth.value))
}
</script>

<template>
  <aside
    class="left-sidebar"
    :class="{ collapsed }"
    :style="{ width: collapsed ? '48px' : `${48 + contentWidth}px` }"
  >
    <nav class="dock">
      <el-tooltip
        v-for="t in TABS"
        :key="t.key"
        :content="t.label"
        placement="right"
        :show-after="300"
      >
        <button
          class="dock-item"
          :class="{ active: !collapsed && activeTab === t.key }"
          :title="t.label"
          @click="onDockClick(t.key)"
        >
          <el-icon :size="20"><component :is="t.icon" /></el-icon>
        </button>
      </el-tooltip>
    </nav>
    <div v-if="!collapsed" class="ls-content" :style="{ width: contentWidth + 'px' }">
      <PaperOutline v-if="activeTab === 'outline'" />
      <LiteraturePanel v-else-if="activeTab === 'library'" />
      <KnowledgeTags v-else-if="activeTab === 'tags'" />
      <ProjectManager v-else-if="activeTab === 'project'" />
      <ThemeSelector v-else />
    </div>
    <ResizeHandle v-if="!collapsed" @drag="onDrag" />
  </aside>
</template>

<style scoped>
.left-sidebar {
  flex: none;
  display: flex;
  min-width: 0;
  height: 100%;
  background: var(--bg-panel);
  border-right: 1px solid var(--border-color);
  transition: width 0.15s;
}

.left-sidebar.collapsed {
  border-right-color: transparent;
}

.dock {
  flex: none;
  width: 48px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 8px 0;
  background: var(--bg-header);
  border-right: 1px solid var(--border-color);
}

.dock-item {
  width: 36px;
  height: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--text-secondary);
  cursor: pointer;
  transition: background 0.15s, color 0.15s;
}

.dock-item:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.dock-item.active {
  background: var(--bg-hover);
  color: var(--accent);
}

.ls-content {
  flex: none;
  min-width: 0;
  height: 100%;
  overflow: hidden;
}
</style>
