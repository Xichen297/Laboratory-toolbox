<template>
  <div>
    <div class="author-detail-header">
      <router-link to="/authors" class="back-link">&larr; All Authors</router-link>
      <h1>{{ authorName }}</h1>
      <p>{{ papers.length }} paper{{ papers.length !== 1 ? 's' : '' }}</p>
    </div>

    <div class="paper-list" v-if="papers.length">
      <router-link
        v-for="paper in papers"
        :key="paper.id"
        :to="`/paper/${paper.id}`"
        class="paper-item"
      >
        <h3>{{ paper.title }}</h3>
        <p class="meta">
          <span class="paper-authors">{{ paper.authors }}</span>
          <span class="paper-date">{{ formatDate(paper.published) }}</span>
        </p>
        <p class="abstract">{{ truncate(paper.abstract, 250) }}</p>
      </router-link>
    </div>

    <div v-else class="empty-state">
      <p>No papers found for this author.</p>
    </div>
  </div>
</template>

<script>
export default {
  name: 'AuthorDetailView',
  data() {
    return {
      authorName: '',
      papers: [],
    }
  },
  watch: {
    '$route.params.name': {
      immediate: true,
      handler() {
        this.fetchAuthor()
      },
    },
  },
  methods: {
    async fetchAuthor() {
      const name = this.$route.params.name
      try {
        const res = await fetch(`/api/author/${encodeURIComponent(name)}`)
        const data = await res.json()
        this.authorName = data.author_name
        this.papers = data.papers
      } catch (err) {
        console.error('Failed to fetch author detail:', err)
        this.papers = []
      }
    },
    formatDate(date) {
      return date ? date.slice(0, 10) : ''
    },
    truncate(text, len) {
      if (!text) return ''
      return text.length > len ? text.slice(0, len) + '...' : text
    },
  },
}
</script>
