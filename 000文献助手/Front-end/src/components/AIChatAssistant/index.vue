<script setup lang="ts">
/**
 * 文献智能助手 - 全局入口组件
 *
 * 悬浮按钮（右下角圆形）+ 对话窗口的组装与控制。
 * 挂载在 App.vue 中即可在所有页面生效（无需逐页嵌入）。
 *
 * 组件内部维护：
 *   - 消息列表（当前会话，不持久化）
 *   - 输入/发送状态
 *   - 窗口展开/关闭状态
 */
import { ref } from 'vue'
import ChatWindow from './ChatWindow.vue'
import { requestRagAnswer } from './api'
import type { ChatMessageItem } from './api'
import './styles.css'

const WELCOME_MESSAGE: ChatMessageItem = {
  id: 0,
  role: 'assistant',
  content:
    '你好！我是**文献智能助手**，基于本地论文知识库（RAG）为你解答科研问题。\n\n' +
    '你可以这样问我：\n' +
    '- 帮我找一下大模型推理优化相关论文\n' +
    '- 有哪些研究分布式训练系统的文献？',
}

const isOpen = ref(false)
const isSending = ref(false)
const messages = ref<ChatMessageItem[]>([{ ...WELCOME_MESSAGE }])
let nextId = 1

async function handleSend(query: string) {
  if (isSending.value) return
  // 用户消息
  messages.value.push({ id: nextId++, role: 'user', content: query })
  isSending.value = true
  try {
    // RAG 接口调用（当前为 mock，后端就绪后自动切换）
    const resp = await requestRagAnswer({ query, conversation_id: null })
    messages.value.push({
      id: nextId++,
      role: 'assistant',
      content: resp.answer,
      sources: resp.sources,
    })
  } catch (e) {
    messages.value.push({
      id: nextId++,
      role: 'assistant',
      error: true,
      content: `抱歉，请求失败：${e instanceof Error ? e.message : String(e)}`,
    })
  } finally {
    isSending.value = false
  }
}

function toggle() {
  isOpen.value = !isOpen.value
}
</script>

<template>
  <!-- 对话窗口（展开动画由 Transition 提供） -->
  <Transition name="ai-window">
    <ChatWindow
      v-if="isOpen"
      :messages="messages"
      :sending="isSending"
      @send="handleSend"
      @close="isOpen = false"
    />
  </Transition>

  <!-- 悬浮入口按钮 -->
  <button
    class="ai-chat-fab"
    :class="{ 'ai-chat-fab--active': isOpen }"
    :title="isOpen ? '收起文献智能助手' : '文献智能助手'"
    aria-label="文献智能助手"
    @click="toggle"
  >
    <span class="ai-chat-fab-ring"></span>
    <svg
      v-if="!isOpen"
      class="ai-chat-fab-icon"
      width="26"
      height="26"
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
    >
      <path
        d="M12 2.5 13.6 6l3.4 1.4-3.4 1.4L12 12.2l-1.6-3.4L7 7.4 10.4 6 12 2.5Z"
        fill="currentColor"
      />
      <path
        d="M19 10l.9 2.1 2.1.9-2.1.9L19 16l-.9-2.1-2.1-.9 2.1-.9L19 10Z"
        fill="currentColor"
      />
      <circle cx="5" cy="17" r="2.4" fill="currentColor" />
      <path d="M12 15v3M12 21h.01" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
    </svg>
    <svg
      v-else
      class="ai-chat-fab-icon"
      width="22"
      height="22"
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
    >
      <path d="M6 6l12 12M18 6L6 18" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" />
    </svg>
  </button>
</template>
