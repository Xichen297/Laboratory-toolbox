<script setup lang="ts">
import { computed, ref } from 'vue'
import { ChatDotRound } from '@element-plus/icons-vue'
import { useWorkspaceStore } from '@/stores/workspace'
import AIAssistant from '@/components/AIAssistant.vue'
import ResizeHandle from '@/components/ResizeHandle.vue'

const store = useWorkspaceStore()
const width = ref(clamp(Number(localStorage.getItem('ra-width')) || 350))

function clamp(v: number, min = 280, max = 560): number {
  return Math.min(max, Math.max(min, v))
}

/** 折叠状态存于 workspace store（选区操作会自动展开），并持久化 */
const collapsed = computed({
  get: () => store.rightCollapsed,
  set: (v: boolean) => {
    store.rightCollapsed = v
    localStorage.setItem('ra-collapsed', v ? '1' : '0')
  },
})

/** 拖拽中禁用 width 过渡，边框实时跟随鼠标 */
const dragging = ref(false)
let baseWidth = 0

function onDragStart() {
  dragging.value = true
  baseWidth = width.value
}

function onDrag(dx: number) {
  // 手柄在面板左缘：鼠标左移(dx<0)时左缘外移，面板应变宽
  width.value = clamp(baseWidth - dx)
}

function onDragEnd() {
  dragging.value = false
  localStorage.setItem('ra-width', String(width.value))
}
</script>

<template>
  <aside
    class="right-assistant"
    :class="{ collapsed, dragging }"
    :style="{ width: collapsed ? '40px' : width + 'px' }"
  >
    <ResizeHandle v-if="!collapsed" @drag-start="onDragStart" @drag="onDrag" @drag-end="onDragEnd" />
    <template v-if="collapsed">
      <button class="ra-rail" title="展开 AI Copilot" @click="collapsed = false">
        <el-icon :size="18"><ChatDotRound /></el-icon>
        <span class="ra-rail-label">AI</span>
      </button>
    </template>
    <AIAssistant v-else @toggle-collapse="collapsed = true" />
  </aside>
</template>

<style scoped>
.right-assistant {
  flex: none;
  display: flex;
  min-width: 0;
  height: 100%;
  background: var(--bg-panel);
  border-left: 1px solid var(--border-color);
  transition: width 0.15s;
}

.right-assistant.collapsed {
  border-left-color: transparent;
}

/* 拖拽中禁用宽度过渡动画，避免边框滞后于鼠标 */
.right-assistant.dragging {
  transition: none;
}

.ra-rail {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding-top: 14px;
  border: none;
  background: var(--bg-header);
  color: var(--text-secondary);
  cursor: pointer;
  transition: background 0.15s, color 0.15s;
}

.ra-rail:hover {
  background: var(--bg-hover);
  color: var(--accent);
}

.ra-rail-label {
  writing-mode: vertical-rl;
  font-size: 11px;
  letter-spacing: 2px;
}
</style>
