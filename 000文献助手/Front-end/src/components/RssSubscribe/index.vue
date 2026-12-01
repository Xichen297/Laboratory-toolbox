<template>
  <!-- 头部 RSS 订阅按钮（圆形，与颜色/主题/宠物按钮同风格） -->
  <button
    class="rss-btn"
    id="rssBtn"
    title="RSS 订阅每日论文"
    aria-label="RSS 订阅"
    @click="openModal"
  >
    📡
  </button>

  <!-- 订阅弹窗 -->
  <transition name="rss-fade">
    <div class="rss-modal" v-if="visible" @click.self="closeModal">
      <div class="rss-card">
        <h3 class="rss-title">每日论文RSS订阅</h3>
        <p class="rss-desc">
          {{ rssInfo ? rssInfo.description : '每日论文爬取完成后自动生成当天论文的 RSS Feed' }}
        </p>

        <!-- RSS 地址（只读，选中方便复制） -->
        <input
          class="rss-url"
          type="text"
          readonly
          :value="rssInfo ? rssInfo.rss_url : '加载中…'"
          @focus="selectUrl"
        />

        <p class="rss-update" v-if="rssInfo">
          最近更新：{{ rssInfo.last_update }} · 频道：{{ rssInfo.title }}
        </p>

        <p class="rss-error" v-if="error">{{ error }}</p>

        <div class="rss-actions">
          <button class="rss-action" :disabled="!rssInfo" @click="copyUrl">
            复制RSS地址
          </button>
          <a
            class="rss-action rss-action-link"
            :href="rssInfo ? rssInfo.rss_url : '#'"
            target="_blank"
            rel="noopener noreferrer"
          >
            打开RSS地址
          </a>
          <button class="rss-action rss-action-close" @click="closeModal">关闭</button>
        </div>
      </div>
    </div>
  </transition>
</template>

<script setup lang="ts">
/**
 * 每日论文 RSS 订阅 - 头部按钮 + 弹窗组件
 *
 * 挂在 App.vue 头部导航（header-btns 区域），所有页面可见。
 * 打开弹窗时调用 GET /api/rss/info 获取 RSS 地址（动态生成，不写死），
 * 提供「复制地址」与「打开地址」两个操作。
 */
import { ref } from 'vue'
import { requestRssInfo } from './api'
import type { RssInfo } from './api'
import './styles.css'

const visible = ref(false)
const rssInfo = ref<RssInfo | null>(null)
const error = ref('')

/** 打开弹窗并拉取 RSS 订阅信息（每次打开都重新拉取，保证当天日期最新） */
async function openModal() {
  visible.value = true
  if (!rssInfo.value) {
    try {
      rssInfo.value = await requestRssInfo()
    } catch (e) {
      error.value = e instanceof Error ? e.message : String(e)
    }
  }
}

function closeModal() {
  visible.value = false
}

/** 聚焦地址输入框时全选文本，方便手动复制 */
function selectUrl(e: Event) {
  const el = e.target as HTMLInputElement | null
  el?.select()
}

/** 复制 RSS 地址到剪贴板 */
async function copyUrl() {
  if (!rssInfo.value) return
  try {
    await navigator.clipboard.writeText(rssInfo.value.rss_url)
    // 复制成功的轻提示（临时替换按钮文字）
    const btn = document.querySelector('.rss-action') as HTMLButtonElement | null
    if (btn) {
      const origin = btn.textContent
      btn.textContent = '已复制 ✓'
      setTimeout(() => {
        btn.textContent = origin
      }, 1200)
    }
  } catch {
    // 剪贴板不可用（如非安全上下文）时回退：提示手动复制
    alert('复制失败，请手动选择地址复制')
  }
}
</script>
