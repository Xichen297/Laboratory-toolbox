<template>
  <div>
    <section class="hero">
      <h1>arXiv Paper Library</h1>
      <p>Browse and search a curated collection of scientific papers from arXiv</p>
      <form class="search-form" @submit.prevent="goSearch">
        <input
          type="text"
          v-model="searchQuery"
          placeholder="Search by title, author, or keyword..."
          autocomplete="off"
        />
        <button type="submit">Search</button>
      </form>
    </section>

    <section class="stats-grid" v-if="stats">
      <router-link to="/papers" class="stat-card stat-card-link">
        <div class="stat-number">{{ stats.total }}</div>
        <div class="stat-label">Total Papers</div>
      </router-link>
      <router-link to="/authors" class="stat-card stat-card-link">
        <div class="stat-number">{{ stats.author_count }}</div>
        <div class="stat-label">Unique Authors</div>
      </router-link>
      <div class="stat-card">
        <div class="stat-number">{{ earliestYear }}</div>
        <div class="stat-label">Earliest Publication</div>
      </div>
      <div class="stat-card">
        <div class="stat-number">{{ latestYear }}</div>
        <div class="stat-label">Latest Publication</div>
      </div>
      <div class="stat-card stat-card-views">
        <div class="stat-number">{{ pageViews }}</div>
        <div class="stat-label">Today's Views</div>
      </div>
    </section>

    <section class="recent-papers" v-if="recent.length">
      <h2>Recently Added</h2>
      <div class="paper-grid">
        <router-link
          v-for="paper in recent"
          :key="paper.id"
          :to="`/paper/${paper.id}`"
          class="paper-card"
        >
          <h3>{{ paper.title }}</h3>
          <p class="paper-authors">
            <template v-if="getAuthorList(paper.authors).length > 3">
              {{ getAuthorList(paper.authors).slice(0, 3).join(', ') }}
              <em>et al.</em>
            </template>
            <template v-else>
              {{ paper.authors }}
            </template>
          </p>
          <p class="paper-date">{{ formatDate(paper.published) }}</p>
          <p class="paper-snippet">{{ truncate(paper.abstract, 200) }}</p>
        </router-link>
      </div>
      <div class="view-all">
        <router-link to="/papers" class="btn">View All Papers</router-link>
      </div>
    </section>
  </div>
</template>

<script>
export default {
  name: 'HomeView',
  data() {
    return {
      stats: null,
      recent: [],
      searchQuery: '',
    }
  },
  computed: {
    earliestYear() {
      return this.stats?.earliest ? this.stats.earliest.slice(0, 4) : '—'
    },
    latestYear() {
      return this.stats?.latest ? this.stats.latest.slice(0, 4) : '—'
    },
    pageViews() {
      return this.stats?.page_views_today ?? '—'
    },
  },
  methods: {
    async fetchData() {
      try {
        const res = await fetch('/api/home')
        const data = await res.json()
        this.stats = data.stats
        this.recent = data.recent
      } catch (err) {
        console.error('Failed to fetch home data:', err)
      }
    },
    goSearch() {
      if (this.searchQuery.trim()) {
        this.$router.push({ path: '/papers', query: { q: this.searchQuery.trim() } })
      }
    },
    getAuthorList(authors) {
      if (!authors) return []
      return authors.split(',').filter((a) => a.trim())
    },
    formatDate(date) {
      return date ? date.slice(0, 10) : ''
    },
    truncate(text, len) {
      if (!text) return ''
      return text.length > len ? text.slice(0, len) + '...' : text
    },
  },
  mounted() {
    this.fetchData()
  },
}
</script>
