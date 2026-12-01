<template>
  <div>
    <div class="authors-header">
      <h1>Authors</h1>
      <p>{{ authorCount }} authors found</p>
    </div>

    <div class="authors-grid" v-if="authorList.length">
      <div
        v-for="author in authorList"
        :key="author.name"
        class="author-card-wrapper"
        :class="{ 'popup-open': openAuthor === author.name }"
        @mouseenter="openPopup(author.name)"
        @mouseleave="scheduleClose"
      >
        <router-link
          :to="`/author/${encodeURIComponent(author.name)}`"
          class="author-card"
        >
          <div class="stack-visual">
            <div
              v-for="i in Math.min(author.count, 4)"
              :key="i"
              class="stack-bg"
              :style="{
                top: (4 - i) * 4 + 'px',
                left: (4 - i) * 4 + 'px',
                right: (4 - i) * 4 + 'px',
                bottom: (4 - i) * -4 + 'px',
                zIndex: i,
                opacity: 0.25 + (i - 1) * 0.18,
              }"
            ></div>
            <div class="stack-front">
              <span class="author-name">{{ author.name }}</span>
              <span class="author-count">{{ author.count }} paper{{ author.count > 1 ? 's' : '' }}</span>
            </div>
          </div>
        </router-link>
        <div class="author-popup">
          <router-link
            :to="`/author/${encodeURIComponent(author.name)}`"
            class="popup-author-link"
          >
            {{ author.name }}'s Page &rarr;
          </router-link>
          <div class="popup-papers">
            <router-link
              v-for="paper in author.papers"
              :key="paper.id"
              :to="`/paper/${paper.id}`"
              class="popup-paper-card"
            >
              <div class="pp-title">{{ paper.title }}</div>
              <div class="pp-date">{{ formatDate(paper.published) }}</div>
            </router-link>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
export default {
  name: 'AuthorsView',
  data() {
    return {
      authorPapers: {},
      openAuthor: null,
      leaveTimer: null,
    }
  },
  computed: {
    authorList() {
      return Object.entries(this.authorPapers)
        .map(([name, papers]) => ({ name, papers, count: papers.length }))
        .sort((a, b) => b.count - a.count)
    },
    authorCount() {
      return Object.keys(this.authorPapers).length
    },
  },
  methods: {
    async fetchAuthors() {
      try {
        const res = await fetch('/api/authors')
        const data = await res.json()
        this.authorPapers = data.authors
      } catch (err) {
        console.error('Failed to fetch authors:', err)
      }
    },
    openPopup(name) {
      if (this.leaveTimer) {
        clearTimeout(this.leaveTimer)
        this.leaveTimer = null
      }
      this.openAuthor = name
    },
    scheduleClose() {
      if (this.leaveTimer) clearTimeout(this.leaveTimer)
      this.leaveTimer = setTimeout(() => {
        this.openAuthor = null
      }, 100)
    },
    formatDate(date) {
      return date ? date.slice(0, 10) : ''
    },
  },
  mounted() {
    this.fetchAuthors()
    document.addEventListener('keydown', this.onEscape)
  },
  beforeUnmount() {
    document.removeEventListener('keydown', this.onEscape)
  },
  created() {
    this.onEscape = (e) => {
      if (e.key === 'Escape') this.openAuthor = null
    }
  },
}
</script>
