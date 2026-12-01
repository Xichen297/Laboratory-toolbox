<script setup lang="ts">
import { Document, Folder, FolderOpened, Picture, PriceTag, Tickets, DataLine, Film } from '@element-plus/icons-vue'

export interface FileNode {
  name: string
  path: string
  is_dir: boolean
  size: number
  children: FileNode[]
}

const props = defineProps<{
  node: FileNode
  expanded: Set<string>
  currentFile: string
  depth: number
  /** 搜索态：目录全部强制展开 */
  forceOpen?: boolean
}>()

const emit = defineEmits<{
  (e: 'toggle', path: string): void
  (e: 'open', node: FileNode): void
  (e: 'context', node: FileNode, ev: MouseEvent): void
}>()

function isOpen(path: string) {
  return props.forceOpen || props.expanded.has(path)
}

function iconOf(node: FileNode) {
  if (node.is_dir) return isOpen(node.path) ? FolderOpened : Folder
  const n = node.name.toLowerCase()
  if (/\.(png|jpe?g|gif|webp|svg|bmp|ico)$/.test(n)) return Picture
  if (/\.(bib|ris|enw)$/.test(n)) return PriceTag
  if (/\.(json|ya?ml|toml|ini|cfg)$/.test(n)) return Tickets
  if (/\.(py|js|ts|mjs|c|cpp|h|hpp|java|sh|bat|ps1|html|css|vue)$/.test(n)) return DataLine
  if (/\.(mp4|avi|mkv|mov|mp3|wav|flac)$/.test(n)) return Film
  return Document
}

function iconClass(node: FileNode) {
  if (node.is_dir) return 'fi-dir'
  const n = node.name.toLowerCase()
  if (/\.md$|\.markdown$/.test(n)) return 'fi-md'
  if (/\.(png|jpe?g|gif|webp|svg|bmp|ico)$/.test(n)) return 'fi-img'
  if (/\.pdf$/.test(n)) return 'fi-pdf'
  if (/\.(docx?|pptx?|xlsx?|tex)$/.test(n)) return 'fi-doc'
  if (/\.(bib|ris|enw)$/.test(n)) return 'fi-bib'
  if (/\.(json|ya?ml|toml|ini|cfg)$/.test(n)) return 'fi-json'
  if (/\.(py|js|ts|mjs|c|cpp|h|hpp|java|sh|bat|ps1|html|css|vue)$/.test(n)) return 'fi-code'
  return 'fi-default'
}

function formatSize(size: number): string {
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(1)} MB`
}

function onClick() {
  if (props.node.is_dir) emit('toggle', props.node.path)
  else emit('open', props.node)
}
</script>

<template>
  <div class="ftn">
    <div
      class="tree-row"
      :class="{ current: !node.is_dir && node.path === currentFile }"
      :style="{ paddingLeft: `${depth * 14 + 10}px` }"
      :title="node.path"
      @click="onClick"
      @contextmenu.prevent.stop="emit('context', node, $event)"
    >
      <span v-if="node.is_dir" class="tree-arrow" :class="{ open: isOpen(node.path) }"></span>
      <span v-else class="tree-arrow leaf"></span>
      <el-icon class="tree-icon" :class="iconClass(node)">
        <component :is="iconOf(node)" />
      </el-icon>
      <span class="tree-name">{{ node.name }}</span>
      <span v-if="!node.is_dir" class="tree-size">{{ formatSize(node.size) }}</span>
      <span v-else-if="node.children.length" class="tree-count">{{ node.children.length }} 项</span>
    </div>
    <template v-if="node.is_dir && isOpen(node.path)">
      <FileTreeNode
        v-for="child in node.children"
        :key="child.path"
        :node="child"
        :expanded="expanded"
        :current-file="currentFile"
        :depth="depth + 1"
        :force-open="forceOpen"
        @toggle="(p: string) => emit('toggle', p)"
        @open="(n: FileNode) => emit('open', n)"
        @context="(n: FileNode, ev: MouseEvent) => emit('context', n, ev)"
      />
    </template>
  </div>
</template>

<style scoped>
.tree-row {
  display: flex;
  align-items: center;
  gap: 6px;
  padding-top: 4px;
  padding-bottom: 4px;
  padding-right: 8px;
  font-size: 12px;
  color: var(--text-secondary);
  cursor: pointer;
  transition: background 0.15s, color 0.15s;
  white-space: nowrap;
}

.tree-row:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.tree-row.current {
  color: var(--accent);
  background: rgba(74, 158, 255, 0.1);
}

.tree-arrow {
  flex: none;
  width: 10px;
  height: 10px;
  border-right: 1.5px solid currentColor;
  border-bottom: 1.5px solid currentColor;
  transform: rotate(-45deg);
  transition: transform 0.15s;
  opacity: 0.55;
}

.tree-arrow.open {
  transform: rotate(45deg) translate(-2px, -2px);
}

.tree-arrow.leaf {
  visibility: hidden;
}

.tree-icon {
  flex: none;
}

.tree-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
}

.tree-size,
.tree-count {
  flex: none;
  font-size: 10px;
  color: var(--placeholder);
}

/* 文件类型图标配色 */
.fi-dir { color: var(--accent); }
.fi-md { color: #409eff; }
.fi-img { color: #67c23a; }
.fi-pdf { color: #f56c6c; }
.fi-doc { color: #e6a23c; }
.fi-bib { color: #b88230; }
.fi-json { color: #909399; }
.fi-code { color: #9d5ce6; }
.fi-default { color: var(--text-secondary); }
</style>
