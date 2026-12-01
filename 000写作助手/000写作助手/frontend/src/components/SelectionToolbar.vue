<script setup lang="ts">
import { nextTick, onMounted, ref, watch } from 'vue'
import { ChatDotRound } from '@element-plus/icons-vue'

/**
 * anchor：选区首行起点与末行终点的视口坐标。
 * 工具条固定在选区竖直方向的中间位置、靠选区右侧显示；
 * 右侧放不下时自动移到左侧，箭头跟随指向选区。
 */
const props = defineProps<{
  anchor: { startX: number; startY: number; endX: number; endY: number }
}>()

const emit = defineEmits<{
  (e: 'action', action: 'upload' | 'polish' | 'expand' | 'summarize' | 'translate'): void
}>()

const elRef = ref<HTMLElement>()
/** 自校正后的实际位置（渲染后测量真实宽高，不越出视口） */
const left = ref(props.anchor.endX)
const top = ref(props.anchor.startY)
const arrowLeft = ref(false) // false=工具条在选区右侧（箭头指向左）；true=在左侧（箭头指向右）

const GAP = 10

function adjust() {
  nextTick(() => {
    const el = elRef.value
    if (!el) return
    const w = el.offsetWidth
    const h = el.offsetHeight
    let x: number
    let leftSide = false
    if (props.anchor.endX + GAP + w <= window.innerWidth - 8) {
      // 右侧空间充足：贴选区右侧
      x = props.anchor.endX + GAP
    } else if (props.anchor.startX - GAP - w >= 8) {
      // 右侧放不下，左侧空间充足：移到选区左侧
      x = props.anchor.startX - GAP - w
      leftSide = true
    } else {
      // 两侧都放不下：贴视口右缘
      x = Math.max(8, window.innerWidth - w - 8)
    }
    // 竖直方向：对准选区从上到下的中间位置
    const midY = (props.anchor.startY + props.anchor.endY) / 2
    const y = Math.min(Math.max(midY - h / 2, 8), window.innerHeight - h - 8)
    left.value = x
    top.value = y
    arrowLeft.value = leftSide
  })
}

onMounted(adjust)
watch(() => props.anchor, adjust)

const ACTIONS: { key: 'polish' | 'expand' | 'summarize' | 'translate'; label: string }[] = [
  { key: 'polish', label: 'AI润色' },
  { key: 'expand', label: '扩写' },
  { key: 'summarize', label: '总结' },
  { key: 'translate', label: '翻译' },
]
</script>

<template>
  <div
    ref="elRef"
    class="selection-toolbar"
    :class="{ 'arrow-left': arrowLeft }"
    :style="{ left: `${left}px`, top: `${top}px` }"
    @mousedown.prevent
  >
    <button class="st-btn st-upload" title="上传选中文字到 AI 对话框" @click="emit('action', 'upload')">
      <el-icon :size="13"><ChatDotRound /></el-icon>
      发送到对话
    </button>
    <span class="st-divider"></span>
    <button v-for="a in ACTIONS" :key="a.key" class="st-btn" @click="emit('action', a.key)">
      {{ a.label }}
    </button>
  </div>
</template>

<style scoped>
.selection-toolbar {
  position: fixed;
  z-index: 2000;
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 4px;
  background: var(--bg-popup);
  border: 1px solid var(--border-color);
  border-radius: 8px;
  box-shadow: var(--shadow-popup);
  font-size: 12px;
  user-select: none;
}

/* 小箭头：默认在左缘指向左（工具条在选区右侧）；arrow-left 时在右缘指向右（工具条在选区左侧） */
.selection-toolbar::after {
  content: '';
  position: absolute;
  left: -6px;
  top: calc(50% - 6px);
  border-top: 6px solid transparent;
  border-bottom: 6px solid transparent;
  border-right: 6px solid var(--border-color);
}

.selection-toolbar::before {
  content: '';
  position: absolute;
  left: -5px;
  top: calc(50% - 5px);
  border-top: 5px solid transparent;
  border-bottom: 5px solid transparent;
  border-right: 5px solid var(--bg-popup);
}

.selection-toolbar.arrow-left::after {
  left: auto;
  right: -6px;
  border-right: none;
  border-left: 6px solid var(--border-color);
}

.selection-toolbar.arrow-left::before {
  left: auto;
  right: -5px;
  border-right: none;
  border-left: 5px solid var(--bg-popup);
}

.st-btn {
  display: flex;
  align-items: center;
  justify-content: flex-start;
  gap: 6px;
  width: 100%;
  border: none;
  background: transparent;
  color: var(--text-primary);
  padding: 4px 10px;
  border-radius: 5px;
  cursor: pointer;
  white-space: nowrap;
  font-size: 12px;
  transition: background 0.15s, color 0.15s;
}

.st-btn:hover {
  background: var(--bg-hover);
  color: var(--accent);
}

.st-upload {
  color: var(--accent);
  font-weight: 500;
}

.st-divider {
  height: 1px;
  width: 100%;
  margin: 2px 0;
  background: var(--border-color);
}
</style>
