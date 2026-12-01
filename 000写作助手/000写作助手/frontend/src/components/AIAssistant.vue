<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { Fold, Paperclip, Close } from '@element-plus/icons-vue'
import { searchPapers } from '@/api/papers'
import { useWorkspaceStore } from '@/stores/workspace'

const emit = defineEmits<{
  (e: 'toggle-collapse'): void
}>()

interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
}

const store = useWorkspaceStore()

const messages = ref<ChatMessage[]>([
  {
    role: 'assistant',
    content: '你好，我是 AI Writing Copilot。可以帮你润色、扩写、翻译段落，生成 Related Work，或总结论文。',
  },
])

const input = ref('')
const typing = ref(false)
const chatListRef = ref<HTMLElement>()
const inputRef = ref()
const relatedPapers = ref<number | null>(null)

/** 附件 chip 上显示的选中文本预览（压平换行，截断 60 字） */
const attachPreview = computed(() => {
  const t = store.aiAttachment
  if (!t) return ''
  const flat = t.replace(/\s+/g, ' ').trim()
  return flat.length > 60 ? `${flat.slice(0, 60)}…` : flat
})

const QUICK_ACTIONS = [
  {
    label: '润色当前段落',
    build: () => `请润色当前章节「${store.currentSection}」：\n\n${store.currentSectionText}`,
  },
  { label: '生成Related Work', build: () => '请为我生成 Related Work 部分的初稿草稿，需要包含近年相关工作' },
  { label: '推荐引用', build: () => `请为当前章节「${store.currentSection}」推荐合适的参考文献` },
  { label: '总结论文', build: () => '请总结当前论文的核心贡献与要点' },
  { label: '检查逻辑', build: () => `请检查当前章节「${store.currentSection}」的逻辑结构是否合理` },
]

function mockReply(question: string): string {
  // 编辑器选区发来的功能指令：回显选中文字，模拟处理结果
  const selMatch = /^(请润色选中文字|请扩写选中文字|请总结选中文字|请将选中文字翻译为英文)：\n\n([\s\S]*)$/.exec(
    question,
  )
  if (selMatch) {
    const [, cmd, text] = selMatch
    const verbs: Record<string, string> = {
      请润色选中文字: '润色',
      请扩写选中文字: '扩写',
      请总结选中文字: '总结',
      请将选中文字翻译为英文: '英文翻译',
    }
    return `（模拟）已完成${verbs[cmd]}，结果如下：\n\n${text}\n\n（接入真实模型后，此处输出${verbs[cmd]}后的完整内容）`
  }
  if (question.startsWith('请为我生成 Related Work')) {
    return '（模拟）已生成 Related Work 草稿：\n\n1. 先介绍领域背景与早期经典工作；\n2. 按方法论分类梳理近年进展；\n3. 指出这些工作与本研究的差异与动机。\n\n接入真实模型后，这里会输出完整的段落草稿。'
  }
  if (question.startsWith('请为当前章节')) {
    return '（模拟）已根据当前章节上下文筛选出 3 篇高相关文献，并按相关度排序：[@Ngo2017]、[@Marzetta2010]、[@Wang2024]。接入真实模型后，我会给出每篇的引用理由与推荐插入位置。'
  }
  if (question.startsWith('请总结当前论文')) {
    return '（模拟）论文要点：\n\n1. 研究背景与问题定义\n2. 方法设计与创新点\n3. 实验结果与对比\n4. 结论与展望\n\n接入真实模型后，我会基于全文内容生成结构化总结。'
  }
  if (question.startsWith('请检查当前章节')) {
    return '（模拟）逻辑检查结果：\n\n- 章节主题句清晰 ✓\n- 段落之间缺少过渡句，建议补充衔接语\n- 末尾建议增加一小段小结\n\n接入真实模型后，我会给出逐句级检查报告。'
  }
  return `（模拟 AI 回复）已收到你的请求：「${question.slice(0, 80)}${question.length > 80 ? '…' : ''}」。接入真实模型后，我可以基于当前论文上下文生成专业回复。`
}

function ask(question: string) {
  messages.value.push({ role: 'user', content: question })
  typing.value = true
  setTimeout(() => {
    messages.value.push({ role: 'assistant', content: mockReply(question) })
    typing.value = false
  }, 900)
}

function send() {
  const attach = store.aiAttachment
  const text = input.value.trim()
  if ((!text && !attach) || typing.value) return
  // 附件（选中文本）与输入需求组合为一条消息；两者都有时用空行分隔
  const combined = attach ? (text ? `${attach}\n\n${text}` : attach) : text
  ask(combined)
  input.value = ''
  store.setAiAttachment(null)
}

// 消费编辑区工具栏 / 文献库发来的 AI 请求
watch(
  () => store.aiRequest,
  (q) => {
    if (q) {
      ask(q)
      store.aiRequest = null
    }
  },
)

// 选区附加的文本：输入框上方显示 chip，并聚焦输入框等待补充需求
watch(
  () => store.aiAttachment,
  (t) => {
    if (t) {
      nextTick(() => inputRef.value?.focus())
    }
  },
)

watch(
  () => messages.value.length,
  async () => {
    await nextTick()
    chatListRef.value?.scrollTo({ top: chatListRef.value.scrollHeight, behavior: 'smooth' })
  },
)

onMounted(async () => {
  try {
    const data = await searchPapers({ per_page: 1 })
    relatedPapers.value = data.total
  } catch {
    relatedPapers.value = null
  }
})
</script>

<template>
  <div class="assistant-panel">
    <div class="panel-header">
      <span>AI Writing Copilot</span>
      <span class="panel-header-spacer"></span>
      <el-tooltip content="折叠面板" placement="bottom">
        <el-icon class="collapse-btn" @click="emit('toggle-collapse')"><Fold /></el-icon>
      </el-tooltip>
    </div>
    <div class="copilot-context">
      <div class="context-item">
        <span class="context-label">当前章节</span>
        <span class="context-value">{{ store.currentSection }}</span>
      </div>
      <div class="context-item">
        <span class="context-label">关联论文</span>
        <span class="context-value">{{ relatedPapers ?? '—' }} papers</span>
      </div>
    </div>
    <div class="copilot-quick">
      <el-button
        v-for="a in QUICK_ACTIONS"
        :key="a.label"
        size="small"
        plain
        @click="ask(a.build())"
      >
        {{ a.label }}
      </el-button>
    </div>
    <div ref="chatListRef" class="chat-list">
      <div v-for="(m, i) in messages" :key="i" class="chat-row" :class="m.role">
        <div class="chat-bubble">{{ m.content }}</div>
      </div>
      <div v-if="typing" class="chat-row assistant">
        <div class="chat-bubble chat-bubble-typing">AI正在分析论文…</div>
      </div>
    </div>
    <div class="chat-input-bar">
      <div v-if="store.aiAttachment" class="attach-chip">
        <el-icon class="attach-icon"><Paperclip /></el-icon>
        <span class="attach-text" :title="store.aiAttachment">选中文字：{{ attachPreview }}</span>
        <el-icon class="attach-close" @click="store.setAiAttachment(null)"><Close /></el-icon>
      </div>
      <div class="chat-input-row">
        <el-input
          ref="inputRef"
          v-model="input"
          placeholder="向 Copilot 提问…"
          @keyup.enter="send"
        />
        <el-button
          type="primary"
          :disabled="(!input.trim() && !store.aiAttachment) || typing"
          @click="send"
        >发送</el-button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.assistant-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-width: 0;
}

.collapse-btn {
  color: var(--text-secondary);
  cursor: pointer;
  transition: color 0.15s;
}

.collapse-btn:hover {
  color: var(--accent);
}

.copilot-context {
  flex: none;
  display: flex;
  gap: 18px;
  padding: 10px 14px;
  font-size: 12px;
  border-bottom: 1px solid var(--border-color);
  background: var(--bg-panel);
}

.context-item {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.context-label {
  color: var(--text-secondary);
  flex: none;
}

.context-value {
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.copilot-quick {
  flex: none;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 8px 12px;
  border-bottom: 1px solid var(--border-color);
  background: var(--bg-panel);
}

.chat-list {
  flex: 1;
  overflow-y: auto;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.chat-row {
  display: flex;
}

.chat-row.user {
  justify-content: flex-end;
}

.chat-row.assistant {
  justify-content: flex-start;
}

.chat-bubble {
  max-width: 85%;
  padding: 10px 12px;
  border-radius: 10px;
  font-size: 13px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}

.chat-row.user .chat-bubble {
  background: var(--bubble-user);
  color: #ffffff;
  border-bottom-right-radius: 2px;
}

.chat-row.assistant .chat-bubble {
  background: var(--bg-hover);
  border: 1px solid var(--border-color);
  border-bottom-left-radius: 2px;
}

.chat-bubble-typing {
  color: var(--text-secondary);
}

.chat-input-bar {
  flex: none;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px;
  border-top: 1px solid var(--border-color);
  background: var(--bg-panel);
}

.chat-input-row {
  display: flex;
  gap: 8px;
  min-width: 0;
}

.chat-input-row .el-input {
  flex: 1;
  min-width: 0;
}

/* 选中文本附件 chip：凸起浮在输入框上方，点击 × 可移除 */
.attach-chip {
  display: flex;
  align-items: center;
  gap: 6px;
  align-self: flex-start;
  min-width: 0;
  max-width: 100%;
  padding: 4px 8px 4px 10px;
  background: var(--bg-hover);
  border: 1px solid var(--accent);
  border-radius: 12px;
  font-size: 12px;
  color: var(--text-primary);
  box-shadow: var(--shadow-popup);
}

.attach-icon {
  flex: none;
  color: var(--accent);
}

.attach-text {
  flex: 1 1 auto;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.attach-close {
  flex: none;
  cursor: pointer;
  color: var(--text-secondary);
  border-radius: 50%;
  transition: color 0.15s, background 0.15s;
}

.attach-close:hover {
  color: var(--accent);
  background: var(--bg-hover);
}
</style>
