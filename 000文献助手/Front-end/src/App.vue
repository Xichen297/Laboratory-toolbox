<template>
  <!-- Color accent popover -->
  <div class="color-popover" :class="{ visible: showColorPopover }">
    <h4>Accent Color</h4>
    <div class="swatch-grid">
      <div
        v-for="s in swatches"
        :key="s.name"
        class="swatch"
        :class="{ active: currentAccent === s.name }"
        :style="{ background: s.color }"
        :title="s.label"
        @click.stop="selectAccent(s.name)"
      ></div>
    </div>
  </div>

  <!-- Pet popover -->
  <div
    class="pet-popover"
    :class="{ visible: showPetPopover }"
    @mouseenter="showPetPopover = true"
    @mouseleave="showPetPopover = false"
  >
    <!-- <h4>Desktop Pets</h4>
    <div class="pet-option" @click.stop="showCat = !showCat">
      <span class="pet-emoji">🐈</span>
      <span class="pet-label">Cat</span>
      <span class="pet-switch" :class="{ on: showCat }"></span>
    </div>
    <div class="pet-option" @click.stop="showMonkey = !showMonkey">
      <span class="pet-emoji">🐒</span>
      <span class="pet-label">Monkey</span>
      <span class="pet-switch" :class="{ on: showMonkey }"></span>
    </div> -->
  </div>

  <header class="site-header">
    <div class="container">
      <router-link to="/" class="logo">arXiv Paper Library</router-link>
      <nav>
        <router-link to="/">Home</router-link>
        <router-link to="/papers">Browse Papers</router-link>
        <router-link to="/authors">Authors</router-link>
        <span class="header-btns">
          <button
            class="color-btn"
            id="colorBtn"
            title="Change accent color"
            aria-label="Change accent color"
            @click.stop="toggleColorPopover"
          >
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
              <circle cx="8" cy="8" r="7" stroke="currentColor" stroke-width="1.2" />
              <path d="M8 1a7 7 0 0 1 0 14" fill="currentColor" opacity="0.4" />
              <path d="M8 1a7 7 0 0 0 0 14" fill="currentColor" opacity="0.2" />
              <circle cx="8" cy="8" r="2.5" fill="currentColor" />
            </svg>
          </button>
          <button
            class="theme-toggle"
            id="themeToggle"
            title="Toggle dark/light theme"
            aria-label="Toggle theme"
            @click="toggleTheme"
          >
            {{ isDark ? '🌙' : '☀️' }}
          </button>

          <!-- <button
            class="pet-btn"
            id="petBtn"
            title="Desktop pets"
            aria-label="Desktop pets"
            @mouseenter="showPetPopover = true"
          >
            🐱
          </button> -->

          <!-- 每日论文 RSS 订阅（按钮 + 弹窗，组件自包含） -->
          <RssSubscribe />
        </span>
      </nav>
    </div>
  </header>

  <main class="container">
    <router-view />
  </main>

  <footer class="site-footer">
    <div class="container">
      <p>&copy; 2026 arXiv Paper Library. Data sourced from arXiv API.</p>
    </div>
  </footer>

  <!-- Welcome overlay -->
  <transition name="welcome-fade">
    <div class="welcome-overlay" v-if="showWelcome" @click="dismissWelcome">
      <div class="welcome-card" @click.stop>
        <h1 class="welcome-title">Hello</h1>
        <p class="welcome-sub">Welcome to arXiv Paper Library</p>
        <button class="welcome-btn" @click="dismissWelcome">Enter</button>
      </div>
    </div>
  </transition>

  <!-- Desktop pets -->
  <!-- <div
    class="desk-pet desk-cat"
    :class="{ hidden: !showCat }"
    @click="bounceCat"
    ref="catRef"
  >🐈</div>
  <div
    class="desk-pet desk-monkey"
    :class="{ hidden: !showMonkey }"
    @click="flipMonkey"
    ref="monkeyRef"
  >🐒</div> -->

  <!-- 文献智能助手（全局悬浮，所有页面可见） -->
  <AIChatAssistant />
</template>

<script>
import AIChatAssistant from './components/AIChatAssistant/index.vue'
import RssSubscribe from './components/RssSubscribe/index.vue'

export default {
  name: 'App',
  components: {
    AIChatAssistant,
    RssSubscribe,
  },
  data() {
    return {
      isDark: false,
      currentAccent: 'blue',
      showColorPopover: false,
      showPetPopover: false,
      showWelcome: false,
      showCat: true,
      showMonkey: true,
      swatches: [
        { name: 'blue', color: '#003b71', label: 'Blue' },
        { name: 'teal', color: '#006d6f', label: 'Teal' },
        { name: 'green', color: '#1b6d30', label: 'Green' },
        { name: 'purple', color: '#5c2d91', label: 'Purple' },
        { name: 'orange', color: '#c75100', label: 'Orange' },
        { name: 'rose', color: '#a3173b', label: 'Rose' },
      ],
      accents: {
        blue: { light: ['#003b71', '#00264a', '#0066a1'], dark: ['#4da3d1', '#3a8ab8', '#5db9e8'] },
        teal: { light: ['#006d6f', '#005055', '#008a8c'], dark: ['#4db8b8', '#3a9e9e', '#5dc8c8'] },
        green: { light: ['#1b6d30', '#145222', '#228b3a'], dark: ['#4dba6a', '#3a9e55', '#5dcc7a'] },
        purple: { light: ['#5c2d91', '#442070', '#7a3db8'], dark: ['#9a6dd7', '#8055c0', '#aa80e0'] },
        orange: { light: ['#c75100', '#9a3e00', '#e86000'], dark: ['#e08840', '#cc7030', '#f0a050'] },
        rose: { light: ['#a3173b', '#7a0f2a', '#c41e4a'], dark: ['#d46070', '#c04858', '#e07080'] },
      },
    }
  },
  watch: {
    showCat(val) {
      localStorage.setItem('pet_deskCat', val ? '1' : '0')
    },
    showMonkey(val) {
      localStorage.setItem('pet_deskMonkey', val ? '1' : '0')
    },
  },
  methods: {
    getCurrentTheme() {
      return this.isDark ? 'dark' : 'light'
    },
    applyAccent(name) {
      this.currentAccent = name
      const mode = this.getCurrentTheme()
      const colors = this.accents[name][mode]
      document.documentElement.style.setProperty('--primary', colors[0])
      document.documentElement.style.setProperty('--primary-dark', colors[1])
      document.documentElement.style.setProperty('--primary-light', colors[2])
      document.documentElement.setAttribute('data-accent', name)
    },
    setTheme(mode) {
      this.isDark = mode === 'dark'
      document.documentElement.setAttribute('data-theme', mode)
      this.applyAccent(this.currentAccent)
    },
    toggleTheme() {
      const next = this.isDark ? 'light' : 'dark'
      this.setTheme(next)
      localStorage.setItem('theme', next)
    },
    selectAccent(name) {
      this.applyAccent(name)
      localStorage.setItem('accent', name)
      this.showColorPopover = false
    },
    toggleColorPopover() {
      this.showColorPopover = !this.showColorPopover
    },
    dismissWelcome() {
      this.showWelcome = false
      localStorage.setItem('welcome_shown', '1')
    },
    closePopovers(e) {
      if (this.showColorPopover) {
        this.showColorPopover = false
      }
    },
    bounceCat() {
      const el = this.$refs.catRef
      if (!el) return
      el.style.animation = 'none'
      void el.offsetHeight
      el.style.animation = 'catBounce 0.5s ease'
      el.addEventListener(
        'animationend',
        () => {
          el.style.animation = 'catWalk 14s linear infinite'
        },
        { once: true },
      )
    },
    flipMonkey() {
      const el = this.$refs.monkeyRef
      if (!el) return
      el.classList.remove('idle')
      el.style.animation = 'none'
      void el.offsetHeight
      el.style.animation = 'monkeyFlip 0.7s ease'
      el.addEventListener(
        'animationend',
        () => {
          el.classList.add('idle')
          el.style.animation = 'monkeySwing 3s ease-in-out infinite'
        },
        { once: true },
      )
    },
  },
  mounted() {
    // Init theme from localStorage
    const savedTheme = localStorage.getItem('theme')
    const savedAccent = localStorage.getItem('accent') || 'blue'
    if (savedTheme) this.setTheme(savedTheme)
    this.applyAccent(savedAccent)

    // Init pet visibility
    this.showCat = localStorage.getItem('pet_deskCat') !== '0'
    this.showMonkey = localStorage.getItem('pet_deskMonkey') !== '0'

    // Show welcome only on first visit
    if (!localStorage.getItem('welcome_shown')) {
      this.showWelcome = true
    }

    // Close popovers on outside click
    document.addEventListener('click', this.closePopovers)
  },
  beforeUnmount() {
    document.removeEventListener('click', this.closePopovers)
  },
}
</script>
