<script setup lang="ts">
import { ref, watch } from 'vue'
import { Back, FolderOpened } from '@element-plus/icons-vue'
import { listProjectDir } from '@/api/backend'

const visible = defineModel<boolean>({ default: false })
const emit = defineEmits<{
  (e: 'select', path: string): void
}>()

interface DirEntry {
  path: string
  name: string
}

const currentPath = ref('')
const parentPath = ref<string | null>(null)
const dirs = ref<DirEntry[]>([])
const loading = ref(false)
const error = ref('')

async function load(path: string) {
  loading.value = true
  error.value = ''
  try {
    const data = await listProjectDir(path)
    currentPath.value = data.path
    parentPath.value = data.parent
    dirs.value = data.dirs
  } catch (e) {
    error.value = (e as Error).message
    dirs.value = []
  } finally {
    loading.value = false
  }
}

watch(visible, (v) => {
  if (v) load('')
})

function enter(entry: DirEntry) {
  load(entry.path)
}

function goUp() {
  if (parentPath.value !== null) load(parentPath.value ?? '')
}
</script>

<template>
  <el-dialog v-model="visible" title="选择工程目录" width="520px" :append-to-body="true">
    <div class="dir-browser">
      <div class="dir-path-bar">
        <el-button size="small" :disabled="parentPath === null" @click="goUp">
          <el-icon><Back /></el-icon>
        </el-button>
        <span class="dir-path" :title="currentPath || '（根目录）'">{{ currentPath || '（选择盘符）' }}</span>
      </div>
      <div v-loading="loading" class="dir-list">
        <div v-if="error" class="dir-empty">{{ error }}</div>
        <button v-for="d in dirs" :key="d.path" class="dir-row" @click="enter(d)">
          <el-icon class="dir-icon"><FolderOpened /></el-icon>
          <span class="dir-name">{{ d.name }}</span>
        </button>
        <div v-if="!loading && dirs.length === 0 && !error" class="dir-empty">该目录没有子文件夹</div>
      </div>
    </div>
    <template #footer>
      <span class="dir-hint">点击文件夹进入，选好后点击下方按钮打开为工程</span>
      <el-button @click="visible = false">取消</el-button>
      <el-button
        type="primary"
        :disabled="!currentPath"
        @click="emit('select', currentPath); visible = false"
      >打开此目录</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.dir-browser {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.dir-path-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border: 1px solid var(--border-color);
  border-radius: 6px;
  background: var(--bg-quote);
}

.dir-path {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: var(--editor-font);
  font-size: 12px;
  color: var(--text-primary);
}

.dir-list {
  height: 300px;
  overflow-y: auto;
  border: 1px solid var(--border-color);
  border-radius: 6px;
  display: flex;
  flex-direction: column;
}

.dir-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 12px;
  border: none;
  background: transparent;
  cursor: pointer;
  text-align: left;
  font-size: 13px;
  color: var(--text-primary);
  transition: background 0.15s;
}

.dir-row:hover {
  background: var(--bg-hover);
}

.dir-icon {
  flex: none;
  color: var(--accent);
}

.dir-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dir-empty {
  padding: 24px;
  text-align: center;
  color: var(--text-secondary);
  font-size: 12px;
  line-height: 1.6;
}

.dir-hint {
  margin-right: 12px;
  font-size: 12px;
  color: var(--text-secondary);
}
</style>
