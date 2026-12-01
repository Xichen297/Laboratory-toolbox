<script setup lang="ts">
/**
 * ChatMessage - 单条对话消息
 *
 * - 用户消息：右侧渐变气泡
 * - AI 消息：左侧卡片 + Markdown 渲染 + 参考文献引用区（RAG 预留）
 * - 错误消息：红色警示样式
 */
import { ref } from 'vue'
import MarkdownText from './MarkdownText.vue'
import type { ChatMessageItem } from './api'

const props = defineProps<{
  message: ChatMessageItem
}>()

const sourcesOpen = ref(false)
</script>

<template>
  <div
    class="ai-chat-msg"
    :class="[
      `ai-chat-msg--${message.role}`,
      { 'ai-chat-msg--error': message.error },
    ]"
  >
    <!-- AI 侧头像 -->
    <div v-if="message.role === 'assistant'" class="ai-chat-msg-avatar">
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path
          d="M12 2.5 13.6 6l3.4 1.4-3.4 1.4L12 12.2l-1.6-3.4L7 7.4 10.4 6 12 2.5Z"
          fill="currentColor"
        />
        <path
          d="M19 10l.9 2.1 2.1.9-2.1.9L19 16l-.9-2.1-2.1-.9 2.1-.9L19 10Z"
          fill="currentColor"
        />
        <circle cx="5" cy="17" r="2.4" fill="currentColor" />
      </svg>
    </div>

    <div class="ai-chat-msg-body">
      <!-- 消息气泡 -->
      <div class="ai-chat-msg-bubble">
        <MarkdownText v-if="message.role === 'assistant'" :text="message.content" />
        <div v-else class="ai-chat-msg-text">{{ message.content }}</div>
      </div>

      <!-- 参考文献引用区（RAG 检索结果预留） -->
      <div v-if="message.sources && message.sources.length > 0" class="ai-chat-sources">
        <button
          class="ai-chat-sources-toggle"
          @click="sourcesOpen = !sourcesOpen"
        >
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path d="M4 6h16M4 12h10M4 18h7" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
          </svg>
          参考文献（{{ message.sources.length }}）
          <span class="ai-chat-sources-arrow" :class="{ open: sourcesOpen }">▾</span>
        </button>
        <ul v-show="sourcesOpen" class="ai-chat-sources-list">
          <li v-for="(source, index) in message.sources" :key="index" class="ai-chat-source">
            <span class="ai-chat-source-title">{{ source.title }}</span>
            <span v-if="source.page" class="ai-chat-source-page">P{{ source.page }}</span>
            <p class="ai-chat-source-content">{{ source.content }}</p>
          </li>
        </ul>
      </div>
    </div>
  </div>
</template>
