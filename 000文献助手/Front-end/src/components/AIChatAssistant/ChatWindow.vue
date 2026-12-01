<script setup lang="ts">
/**
 * ChatWindow - 对话窗口
 *
 * 顶部：助手名称 + 在线状态；中部：消息列表（自动滚动到底）+ typing 动画；
 * 底部：输入框（Enter 发送 / Shift+Enter 换行）+ 发送按钮（含加载状态）。
 *
 * 消息列表状态由入口组件 index.vue 统一维护，本组件只负责展示与交互。
 */
import { nextTick, ref, watch } from 'vue'
import ChatMessage from './ChatMessage.vue'
import type { ChatMessageItem } from './api'

const props = defineProps<{
  messages: ChatMessageItem[]
  sending: boolean
}>()

const emit = defineEmits<{
  send: [query: string]
  close: []
}>()

const draft = ref('')
const bodyRef = ref<HTMLElement | null>(null)

function scrollToBottom() {
  const el = bodyRef.value
  if (el) el.scrollTop = el.scrollHeight
}

// 新消息 / 发送状态变化时滚动到底部
watch(
  () => [props.messages.length, props.sending] as const,
  () => {
    void nextTick(scrollToBottom)
  },
)

function onKeydown(e: KeyboardEvent) {
  // Enter 发送，Shift+Enter 换行；输入法组词中不触发
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    send()
  }
}

function adjustHeight(el: HTMLTextAreaElement) {
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 140)}px`
}

function send() {
  const query = draft.value.trim()
  if (!query || props.sending) return
  emit('send', query)
  draft.value = ''
  // 发送后重置输入框高度
  const ta = bodyRef.value?.parentElement?.querySelector('textarea') as HTMLTextAreaElement | null
  if (ta) ta.style.height = 'auto'
}
</script>

<template>
  <section class="ai-chat-window" role="dialog" aria-label="文献智能助手">
    <!-- 顶栏 -->
    <header class="ai-chat-head">
      <div class="ai-chat-head-info">
        <div class="ai-chat-head-logo">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path
              d="M12 2.5 13.6 6l3.4 1.4-3.4 1.4L12 12.2l-1.6-3.4L7 7.4 10.4 6 12 2.5Z"
              fill="currentColor"
            />
            <path
              d="M19 10l.9 2.1 2.1.9-2.1.9L19 16l-.9-2.1-2.1-.9 2.1-.9L19 10Z"
              fill="currentColor"
            />
          </svg>
        </div>
        <div>
          <h2 class="ai-chat-head-title">文献智能助手</h2>
          <p class="ai-chat-head-status">
            <span class="ai-chat-dot"></span>
            基于 RAG 文献库
          </p>
        </div>
      </div>
      <button class="ai-chat-close" title="关闭" aria-label="关闭" @click="emit('close')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M6 6l12 12M18 6L6 18" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
        </svg>
      </button>
    </header>

    <!-- 消息区 -->
    <div class="ai-chat-body" ref="bodyRef">
      <ChatMessage v-for="msg in messages" :key="msg.id" :message="msg" />
      <!-- typing 加载动画 -->
      <div v-if="sending" class="ai-chat-typing" aria-label="正在思考">
        <span class="ai-chat-typing-dot"></span>
        <span class="ai-chat-typing-dot"></span>
        <span class="ai-chat-typing-dot"></span>
      </div>
    </div>

    <!-- 输入区 -->
    <footer class="ai-chat-input">
      <textarea
        v-model="draft"
        class="ai-chat-textarea"
        rows="1"
        placeholder="输入你的科研问题…（Enter 发送，Shift+Enter 换行）"
        :disabled="sending"
        @keydown="onKeydown"
        @input="adjustHeight($event.target as HTMLTextAreaElement)"
      ></textarea>
      <button
        class="ai-chat-send"
        :class="{ 'ai-chat-send--loading': sending }"
        :disabled="sending || !draft.trim()"
        :title="sending ? '回答生成中…' : '发送'"
        aria-label="发送"
        @click="send"
      >
        <svg v-if="!sending" width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path
            d="M4 12 20 4l-4 16-4.5-6.5L4 12Z"
            fill="currentColor"
            stroke="currentColor"
            stroke-width="1.4"
            stroke-linejoin="round"
          />
        </svg>
        <span v-else class="ai-chat-spinner" aria-hidden="true"></span>
      </button>
    </footer>
  </section>
</template>
