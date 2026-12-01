<script setup lang="ts">
const emit = defineEmits<{
  (e: 'drag-start'): void
  (e: 'drag', dx: number): void
  (e: 'drag-end'): void
}>()

function onDown(e: MouseEvent) {
  e.preventDefault()
  // 以按下点为基准累计总位移，比逐帧 movementX 更跟手
  const startX = e.clientX
  emit('drag-start')
  const move = (ev: MouseEvent) => emit('drag', ev.clientX - startX)
  const up = () => {
    window.removeEventListener('mousemove', move)
    window.removeEventListener('mouseup', up)
    document.body.classList.remove('col-resizing')
    emit('drag-end')
  }
  window.addEventListener('mousemove', move)
  window.addEventListener('mouseup', up)
  document.body.classList.add('col-resizing')
}
</script>

<template>
  <div class="resize-handle" @mousedown="onDown"></div>
</template>

<style scoped>
.resize-handle {
  flex: none;
  width: 5px;
  cursor: col-resize;
  background: transparent;
  transition: background 0.15s;
  touch-action: none;
  user-select: none;
}

.resize-handle:hover,
.resize-handle:active {
  background: var(--accent);
}
</style>
