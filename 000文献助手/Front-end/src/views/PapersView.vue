<template>
  <div class="papers-layout">
    <!-- Sidebar -->
    <aside class="sidebar">
      <h3>Filters</h3>

      <!-- Active filter tags -->
      <div class="active-filters" v-if="hasActiveFilters">
        <span class="filter-label">Active:</span>
        <button
          v-if="query.q"
          class="filter-tag"
          :title="'Remove search'"
          @click="removeFilter('q')"
        >
          "{{ query.q.length > 30 ? query.q.slice(0, 30) + '...' : query.q }}" &times;
        </button>
        <button
          v-if="query.year_from || query.year_to"
          class="filter-tag"
          title="Remove year filter"
          @click="removeFilter('year')"
        >
          {{ query.year_from || '...' }} – {{ query.year_to || '...' }} &times;
        </button>
        <button
          v-if="query.author"
          class="filter-tag"
          title="Remove author filter"
          @click="removeFilter('author')"
        >
          Author: {{ query.author.length > 20 ? query.author.slice(0, 20) + '...' : query.author }} &times;
        </button>
        <button
          v-if="query.category"
          class="filter-tag"
          title="Remove category filter"
          @click="removeFilter('category')"
        >
          {{ categoryLabel(query.category) }} &times;
        </button>
      </div>

      <!-- Categories -->
      <div class="filter-group" v-if="categories.length">
        <h4>Categories</h4>
        <input
          type="text"
          class="filter-text-input"
          placeholder="Search categories..."
          v-model="categorySearch"
        />
        <ul class="author-quick-list category-list">
          <li v-for="c in filteredCategories" :key="c.name">
            <a
              href="#"
              :class="{ active: query.category === c.name }"
              @click.prevent="setCategory(c.name)"
            >
              <span>{{ categoryLabel(c.name) }}</span>
              <span class="count">{{ c.count }}</span>
            </a>
          </li>
        </ul>
        <p v-if="categorySearch && !filteredCategories.length" class="filter-empty">
          No matching categories
        </p>
      </div>

      <!-- Year Range -->
      <div class="filter-group">
        <h4>Year Range</h4>
        <div class="year-range">
          <input
            type="number"
            class="yr-input"
            placeholder="From"
            v-model="yearFrom"
            min="1900"
            max="2099"
            @keydown.enter="applyFilters"
          />
          <span class="yr-sep">–</span>
          <input
            type="number"
            class="yr-input"
            placeholder="To"
            v-model="yearTo"
            min="1900"
            max="2099"
            @keydown.enter="applyFilters"
          />
        </div>
        <button class="filter-apply-btn" @click="applyFilters">Apply</button>
      </div>

      <!-- Author Filter -->
      <div class="filter-group">
        <h4>Author</h4>
        <input
          type="text"
          class="filter-text-input"
          placeholder="Author name..."
          v-model="authorFilter"
          @keydown.enter="applyFilters"
        />
        <button class="filter-apply-btn" @click="applyFilters">Apply</button>
      </div>

      <!-- Popular Authors -->
      <div class="filter-group" v-if="topAuthors.length">
        <h4>Popular Authors</h4>
        <ul class="author-quick-list">
          <li v-for="a in topAuthors.slice(0, 15)" :key="a.name">
            <a href="#" @click.prevent="setAuthorFilter(a.name)">
              {{ a.name }} <span class="count">{{ a.count }}</span>
            </a>
          </li>
        </ul>
      </div>

      <a href="#" class="clear-all-btn" @click.prevent="clearAll">Clear All Filters</a>
    </aside>

    <!-- Main Content -->
    <div class="main-content">
      <div class="search-header">
        <div class="search-bar">
          <input
            type="text"
            v-model="searchQuery"
            placeholder="Search papers... (AND, OR, NOT, &quot;phrases&quot;, wildcard*)"
            autocomplete="off"
            @keydown.enter="doSearch"
          />
          <select :value="sortBy" @change="onSortChange">
            <option value="relevance" :disabled="!query.q">Relevance</option>
            <option value="newest">Newest</option>
            <option value="oldest">Oldest</option>
            <option value="title">Title A-Z</option>
          </select>
          <button @click="doSearch">Search</button>
        </div>
        <p class="result-info">
          <template v-if="hasActiveFilters">
            Found <strong>{{ total }}</strong> result(s)
            <template v-if="query.q"> for "<strong>{{ query.q }}</strong>"</template>
          </template>
          <template v-else>
            Showing {{ total }} papers
          </template>
          <span class="search-tip" v-if="query.q && total > 0">Sorted by relevance</span>
        </p>
      </div>

      <!-- Paper List -->
      <div v-if="papers.length" class="paper-list">
        <router-link
          v-for="paper in papers"
          :key="paper.id"
          :to="`/paper/${paper.id}`"
          class="paper-item"
        >
          <h3>{{ paper.title }}</h3>
          <p class="meta">
            <span class="paper-authors">
              <template v-if="getAuthorList(paper.authors).length > 4">
                {{ getAuthorList(paper.authors).slice(0, 4).join(', ') }} <em>et al.</em>
              </template>
              <template v-else>
                {{ paper.authors }}
              </template>
            </span>
            <span class="paper-date">{{ formatDate(paper.published) }}</span>
          </p>
          <p class="abstract">{{ truncate(paper.abstract, 250) }}</p>
        </router-link>
      </div>

      <!-- Empty State -->
      <div v-else class="empty-state">
        <p>No papers found.</p>
        <a href="#" class="btn" @click.prevent="clearAll">Clear All Filters</a>
      </div>

      <!-- Pagination -->
      <div class="pagination" v-if="totalPages > 1">
        <router-link
          v-if="page > 1"
          :to="pageLink(page - 1)"
          class="page-btn"
        >&laquo; Prev</router-link>

        <template v-for="p in visiblePages" :key="p">
          <span v-if="p === '...'" class="page-btn dots">...</span>
          <router-link
            v-else
            :to="pageLink(p)"
            class="page-btn"
            :class="{ active: p === page }"
          >{{ p }}</router-link>
        </template>

        <router-link
          v-if="page < totalPages"
          :to="pageLink(page + 1)"
          class="page-btn"
        >Next &raquo;</router-link>
      </div>

      <!-- Page Jump & Per Page -->
      <div class="pagination-controls" v-if="totalPages > 0">
        <div class="page-jump-form">
          <label>Page</label>
          <input
            type="number"
            class="page-jump-input"
            min="1"
            :max="totalPages"
            :value="page"
            @keydown.enter="jumpToPage($event)"
          />
          <span class="page-total">/ {{ totalPages }}</span>
          <button class="page-btn page-go-btn" @click="jumpToPage($event)">Go</button>
        </div>
        <div class="per-page-form">
          <label>Per page</label>
          <select v-model="perPage" @change="changePerPage">
            <option :value="10">10</option>
            <option :value="20">20</option>
            <option :value="50">50</option>
            <option :value="100">100</option>
          </select>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
export default {
  name: 'PapersView',
  data() {
    return {
      papers: [],
      total: 0,
      totalPages: 1,
      page: 1,
      perPage: 20,
      topAuthors: [],
      categories: [],
      query: {
        q: '',
        sort: 'relevance',
        year_from: '',
        year_to: '',
        author: '',
        category: '',
      },
      searchQuery: '',
      sortBy: 'relevance',
      yearFrom: '',
      yearTo: '',
      authorFilter: '',
      categorySearch: '',
    }
  },
  computed: {
    hasActiveFilters() {
      return !!(
        this.query.q ||
        this.query.year_from ||
        this.query.year_to ||
        this.query.author ||
        this.query.category
      )
    },
    visiblePages() {
      const pages = []
      for (let i = 1; i <= this.totalPages; i++) {
        if (
          i <= 3 ||
          i > this.totalPages - 3 ||
          (i >= this.page - 1 && i <= this.page + 1)
        ) {
          if (pages.length && pages[pages.length - 1] !== '...' && i - pages[pages.length - 1] > 1) {
            pages.push('...')
          }
          pages.push(i)
        }
      }
      return pages
    },
    filteredCategories() {
      const q = this.categorySearch.trim().toLowerCase().replace(/_/g, ' ')
      if (!q) return this.categories
      return this.categories.filter((c) =>
        c.name.toLowerCase().replace(/_/g, ' ').includes(q)
      )
    },
  },
  watch: {
    '$route.query': {
      immediate: true,
      handler() {
        this.readQueryParams()
        this.fetchPapers()
      },
    },
  },
  methods: {
    categoryLabel(name) {
      return name.replace(/_/g, ' ')
    },
    readQueryParams() {
      const q = this.$route.query
      this.query.q = (q.q || '').trim()
      this.query.sort = q.sort || (this.query.q ? 'relevance' : 'newest')
      this.query.year_from = (q.year_from || '').trim()
      this.query.year_to = (q.year_to || '').trim()
      this.query.author = (q.author || '').trim()
      this.query.category = (q.category || '').trim()
      this.page = parseInt(q.page) || 1
      this.perPage = [10, 20, 50, 100].includes(parseInt(q.per_page)) ? parseInt(q.per_page) : 20

      // Sync local inputs
      this.searchQuery = this.query.q
      this.sortBy = this.query.sort
      this.yearFrom = this.query.year_from
      this.yearTo = this.query.year_to
      this.authorFilter = this.query.author
    },
    buildQueryParams(overrides = {}) {
      const params = { ...this.query, page: this.page, per_page: this.perPage, ...overrides }
      const cleaned = {}
      for (const [k, v] of Object.entries(params)) {
        if (v !== '' && v !== null && v !== undefined) cleaned[k] = v
      }
      return cleaned
    },
    async fetchPapers() {
      try {
        const params = new URLSearchParams(this.buildQueryParams())
        const res = await fetch(`/api/papers?${params.toString()}`)
        const data = await res.json()
        this.papers = data.papers
        this.total = data.total
        this.totalPages = data.total_pages
        this.page = data.page
        this.perPage = data.per_page
        this.topAuthors = data.top_authors
        this.categories = data.categories || []
      } catch (err) {
        console.error('Failed to fetch papers:', err)
      }
    },
    onSortChange(e) {
      this.sortBy = e.target.value
      this.doSearch()
    },
    doSearch() {
      const params = {
        q: this.searchQuery.trim(),
        sort: this.searchQuery.trim() ? this.sortBy : this.sortBy === 'relevance' ? 'newest' : this.sortBy,
        year_from: this.yearFrom,
        year_to: this.yearTo,
        author: this.authorFilter,
        category: this.query.category,
        page: 1,
      }
      this.$router.push({ path: '/papers', query: this.cleanParams(params) })
    },
    applyFilters() {
      const params = {
        q: this.searchQuery.trim(),
        sort: this.sortBy,
        year_from: this.yearFrom,
        year_to: this.yearTo,
        author: this.authorFilter,
        category: this.query.category,
        page: 1,
      }
      this.$router.push({ path: '/papers', query: this.cleanParams(params) })
    },
    removeFilter(type) {
      const params = { ...this.query }
      if (type === 'q') {
        params.q = ''
        this.searchQuery = ''
        params.sort = 'newest'
        this.sortBy = 'newest'
      } else if (type === 'year') {
        params.year_from = ''
        params.year_to = ''
        this.yearFrom = ''
        this.yearTo = ''
      } else if (type === 'author') {
        params.author = ''
        this.authorFilter = ''
      } else if (type === 'category') {
        params.category = ''
      }
      params.page = 1
      this.$router.push({ path: '/papers', query: this.cleanParams(params) })
    },
    setAuthorFilter(name) {
      this.authorFilter = name
      this.applyFilters()
    },
    setCategory(name) {
      const next = this.query.category === name ? '' : name
      const params = { ...this.query, category: next, page: 1 }
      this.$router.push({ path: '/papers', query: this.cleanParams(params) })
    },
    clearAll() {
      this.searchQuery = ''
      this.sortBy = 'newest'
      this.yearFrom = ''
      this.yearTo = ''
      this.authorFilter = ''
      this.$router.push({ path: '/papers' })
    },
    pageLink(p) {
      return { path: '/papers', query: this.buildQueryParams({ page: p }) }
    },
    jumpToPage(e) {
      const input = e.target.closest('.page-jump-form')?.querySelector('.page-jump-input')
      const p = input ? parseInt(input.value) : null
      if (p && p >= 1 && p <= this.totalPages) {
        this.$router.push(this.pageLink(p))
      }
    },
    changePerPage() {
      this.$router.push({ path: '/papers', query: this.buildQueryParams({ page: 1, per_page: this.perPage }) })
    },
    cleanParams(obj) {
      const cleaned = {}
      for (const [k, v] of Object.entries(obj)) {
        if (v !== '' && v !== null && v !== undefined) cleaned[k] = v
      }
      return cleaned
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
}
</script>
