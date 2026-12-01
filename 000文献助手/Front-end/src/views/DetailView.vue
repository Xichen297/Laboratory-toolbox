<template>
  <div class="detail-page">
    <a @click="$router.back()" class="back-link">&larr; Back</a>

    <div class="detail-layout">
      <!-- Outline Sidebar -->
      <aside class="outline-sidebar" v-if="paper">
        <nav class="outline-nav">
          <h4>On This Page</h4>
          <ul>
            <li
              v-for="(item, i) in outline"
              :key="i"
              :class="{ active: activeSection === item.id }"
              :style="{ paddingLeft: (item.level * 14 + 12) + 'px' }"
              @click="scrollToSection(item.id)"
            >
              {{ item.label }}
            </li>
          </ul>
        </nav>
      </aside>

      <!-- Main Content -->
      <div class="detail-main">
      <article class="paper-detail" v-if="paper">
      <header>
        <h1>{{ paper.title }}</h1>
      </header>

      <div class="meta-section">
        <div class="meta-row">
          <span class="label">Authors</span>
          <span class="value">
            <span
              v-for="(author, i) in getAuthorList(paper.authors)"
              :key="i"
              class="author-tag"
            >{{ author }}</span>
          </span>
        </div>
        <div class="meta-row">
          <span class="label">Published</span>
          <span class="value">{{ paper.published }}</span>
        </div>
        <div class="meta-row">
          <span class="label">Last Updated</span>
          <span class="value">{{ paper.updated || paper.published || 'N/A' }}</span>
        </div>
        <div class="meta-row" v-if="paper.categories">
          <span class="label">Categories</span>
          <span class="value">
            <span
              v-for="(cat, i) in (paper.categories || '').split(/\s+/).filter(Boolean)"
              :key="i"
              class="category-tag"
            >{{ cat }}</span>
          </span>
        </div>
        <div class="meta-row">
          <span class="label">arXiv ID</span>
          <span class="value">{{ paper.arxiv_id }}</span>
        </div>
        <div class="meta-row">
          <span class="label">arXiv URL</span>
          <span class="value">
            <a :href="arxivUrl" target="_blank" class="mono-link">{{ arxivUrl }}</a>
          </span>
        </div>
        <div class="meta-row" v-if="paper.pdf_url">
          <span class="label">PDF URL</span>
          <span class="value">
            <a :href="paper.pdf_url" target="_blank" class="mono-link">{{ paper.pdf_url }}</a>
          </span>
        </div>
        <div class="meta-row">
          <span class="label">Status</span>
          <span class="value">
            <span class="status-badge" :class="'status-' + (paper.status || 'active')">
              {{ paper.status || 'active' }}
            </span>
          </span>
        </div>
      </div>

      <div class="action-buttons">
        <a :href="arxivUrl" target="_blank" class="btn btn-outline">View on arXiv</a>
        <template v-if="pdfAvailable">
          <a :href="`/api/papers/${paper.id}/pdf`" target="_blank" class="btn btn-primary">Open PDF</a>
          <a :href="`/api/papers/${paper.id}/pdf`" download class="btn btn-outline">Download PDF</a>
        </template>
        <span v-else class="btn btn-disabled" title="PDF not available locally">PDF Unavailable</span>
      </div>

      <section id="section-abstract" class="abstract-section" v-if="paper.abstract">
        <h2>Abstract</h2>
        <p>{{ paper.abstract }}</p>
        <div class="abstract-stats">
          <span>{{ wordCount }} words</span>
          <span>{{ paper.abstract.length }} characters</span>
        </div>
      </section>

      <!-- Analysis Section -->
      <section id="section-analysis" class="analysis-section">
        <h2>
          AI Analysis
          <span class="analysis-header-actions" v-if="analysisReady">
            <a
              :href="`/api/papers/${paper.id}/analysis?raw=1`"
              download
              class="analysis-download-btn"
              title="Download analysis.json"
            >Download JSON</a>
            <button
              class="analysis-toggle-all-btn analysis-expand-btn"
              @click="expandAllAnalysis"
            >Expand All</button>
            <button
              class="analysis-toggle-all-btn analysis-collapse-btn"
              @click="collapseAllAnalysis"
            >Collapse All</button>
          </span>
        </h2>
        <div class="analysis-body" v-if="analysisReady">
          <div
            v-for="(section, key) in parsedAnalysis"
            :key="key"
            :id="'section-analysis-' + key"
            class="analysis-block"
            :class="{ collapsed: !analysisOpen[key] }"
          >
            <h3 class="analysis-block-title" @click="toggleAnalysis(key)">
              <span class="analysis-arrow">{{ analysisOpen[key] ? '▾' : '▸' }}</span>
              {{ section.title }}
            </h3>
            <div class="analysis-block-body" :class="{ 'body-closed': !analysisOpen[key] }">
              <!-- String value -->
              <p v-if="typeof section.content === 'string'" class="analysis-text">{{ section.content }}</p>
              <!-- Array of objects -->
              <div v-else-if="Array.isArray(section.content)">
                <div
                  v-for="(item, i) in section.content"
                  :key="i"
                  class="analysis-item"
                >
                  <div v-if="typeof item === 'string'" class="analysis-text">{{ item }}</div>
                  <div v-else>
                    <div v-for="(v, k) in item" :key="k" class="analysis-field">
                      <span class="analysis-field-key">{{ k }}</span>
                      <span v-if="typeof v === 'string'" class="analysis-field-val">{{ v }}</span>
                      <ul v-else-if="Array.isArray(v)" class="analysis-list">
                        <li v-for="(sv, si) in v" :key="si">{{ sv }}</li>
                      </ul>
                      <span v-else class="analysis-field-val">{{ JSON.stringify(v) }}</span>
                    </div>
                  </div>
                </div>
              </div>
              <!-- Object -->
              <div v-else-if="typeof section.content === 'object'">
                <div v-for="(v, k) in section.content" :key="k" class="analysis-field">
                  <span class="analysis-field-key">{{ k }}</span>
                  <span v-if="typeof v === 'string'" class="analysis-field-val">{{ v }}</span>
                  <ul v-else-if="Array.isArray(v)" class="analysis-list">
                    <li v-for="(sv, si) in v" :key="si">
                      <template v-if="typeof sv === 'string'">{{ sv }}</template>
                      <div v-else class="analysis-nested-item">
                        <div v-for="(nv, nk) in sv" :key="nk" class="analysis-field">
                          <span class="analysis-field-key">{{ nk }}</span>
                          <span class="analysis-field-val">{{ nv }}</span>
                        </div>
                      </div>
                    </li>
                  </ul>
                  <span v-else class="analysis-field-val">{{ JSON.stringify(v) }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
        <div v-else class="analysis-empty">No analysis data available.</div>
      </section>

      <section id="section-citation-tree" class="citation-tree-section" v-if="paper">
        <h2>Citation Tree</h2>
        <div class="cite-grid">
          <!-- References: papers this paper cites -->
          <div class="cite-column">
            <h3 class="cite-heading ref-heading">
              References ({{ references.length }})
              <span class="cite-dir">&larr; cited by this paper</span>
            </h3>
            <div v-if="references.length === 0" class="cite-empty">
              No reference data collected yet. Run build_cite_db.py to populate.
            </div>
            <div v-else class="cite-list-wrapper">
              <div class="cite-list-inner">
                <div
                  v-for="ref in references.slice(0, refShowCount)"
                  :key="ref.paper_id"
                  class="cite-card ref-card cite-card-link"
                  @click="goToCite(ref)"
                >
                  <div class="cite-card-title">{{ ref.title || 'Untitled' }}</div>
                  <div class="cite-card-meta">
                    <span v-if="ref.authors" class="cite-authors">{{ ref.authors }}</span>
                    <span v-if="ref.year" class="cite-year">{{ ref.year }}</span>
                    <span v-if="ref.venue" class="cite-venue">{{ ref.venue }}</span>
                  </div>
                  <div class="cite-card-stats">
                    <span v-if="ref.citation_count != null" class="cite-count">
                      Cited {{ ref.citation_count }} times
                    </span>
                    <span v-if="ref.local_id" class="cite-local-tag">in library</span>
                  </div>
                </div>
              </div>
              <div v-if="refShowCount < references.length" class="cite-fade">
                <button
                  v-if="references.length - refShowCount > MORE_STEP"
                  class="cite-expand-btn"
                  @click="showMoreRefs"
                >
                  Show More (+{{ MORE_STEP }})
                </button>
                <button
                  v-else
                  class="cite-expand-btn"
                  @click="showAllRefs"
                >
                  Show All ({{ references.length - refShowCount }} more)
                </button>
              </div>
            </div>
            <button
              v-if="refShowCount > VISIBLE_COUNT"
              class="cite-collapse-btn"
              @click="collapseRefs"
            >Collapse</button>
          </div>

          <!-- Citations: papers that cite this paper -->
          <div class="cite-column">
            <h3 class="cite-heading cit-heading">
              Citations ({{ citations.length }})
              <span class="cite-dir">&larr; citing this paper</span>
            </h3>
            <div v-if="citations.length === 0" class="cite-empty">
              No citation data collected yet. Run build_cite_db.py to populate.
            </div>
            <div v-else class="cite-list-wrapper">
              <div class="cite-list-inner">
                <div
                  v-for="cit in citations.slice(0, citShowCount)"
                  :key="cit.paper_id"
                  class="cite-card cit-card cite-card-link"
                  @click="goToCite(cit)"
                >
                  <div class="cite-card-title">{{ cit.title || 'Untitled' }}</div>
                  <div class="cite-card-meta">
                    <span v-if="cit.authors" class="cite-authors">{{ cit.authors }}</span>
                    <span v-if="cit.year" class="cite-year">{{ cit.year }}</span>
                    <span v-if="cit.venue" class="cite-venue">{{ cit.venue }}</span>
                  </div>
                  <div class="cite-card-stats">
                    <span v-if="cit.citation_count != null" class="cite-count">
                      Cited {{ cit.citation_count }} times
                    </span>
                    <span v-if="cit.local_id" class="cite-local-tag">in library</span>
                  </div>
                </div>
              </div>
              <div v-if="citShowCount < citations.length" class="cite-fade">
                <button
                  v-if="citations.length - citShowCount > MORE_STEP"
                  class="cite-expand-btn"
                  @click="showMoreCits"
                >
                  Show More (+{{ MORE_STEP }})
                </button>
                <button
                  v-else
                  class="cite-expand-btn"
                  @click="showAllCits"
                >
                  Show All ({{ citations.length - citShowCount }} more)
                </button>
              </div>
            </div>
            <button
              v-if="citShowCount > VISIBLE_COUNT"
              class="cite-collapse-btn"
              @click="collapseCits"
            >Collapse</button>
          </div>
        </div>
      </section>

      <section id="section-pdf-viewer" class="pdf-viewer" v-if="pdfAvailable">
        <h2>PDF Preview</h2>
        <iframe
          :src="`/api/papers/${paper.id}/pdf#toolbar=0`"
          width="100%"
          height="800px"
          style="border: 1px solid var(--border); border-radius: 4px"
        ></iframe>
      </section>
    </article>
      </div><!-- /detail-main -->
    </div><!-- /detail-layout -->
  </div>
</template>

<script>
export default {
  name: 'DetailView',
  data() {
    return {
      paper: null,
      pdfAvailable: false,
      references: [],
      citations: [],
      analysis: null,
      analysisOpen: {},
      refShowCount: 4,
      citShowCount: 4,
      VISIBLE_COUNT: 4,
      MORE_STEP: 4,
      activeSection: '',
      _scrollRaf: null,
      autoExpandedSections: {},
    }
  },
  computed: {
    wordCount() {
      return this.paper?.abstract ? this.paper.abstract.split(/\s+/).length : 0
    },
    arxivUrl() {
      return this.paper?.arxiv_id ? `https://arxiv.org/abs/${this.paper.arxiv_id}` : '#'
    },
    analysisReady() {
      return this.analysis && !this._analysisIsEmpty(this.analysis)
    },
    parsedAnalysis() {
      if (!this.analysis) return {}
      const source = this._getAnalysisSource()
      if (!source || Object.keys(source).length === 0) return {}
      const keyPriority = {
        '基本信息': 0,
        '论文概述': 1,
        '方法分析': 2,
        '理论分析': 3,
        '创新点': 4,
        '实验分析': 5,
        '不足与局限': 6,
        '可迁移思想': 7,
        '复现信息': 8,
        '科研价值评价': 9,
      }
      const result = {}
      // Sort source keys by priority; unknown keys go after known ones
      const sortedKeys = Object.keys(source).sort((a, b) => {
        const pa = keyPriority[a] ?? 99
        const pb = keyPriority[b] ?? 99
        return pa - pb
      })
      for (const key of sortedKeys) {
        result[key] = {
          title: key,
          content: this._reorderAnalysisSection(key, source[key]),
        }
      }
      return result
    },
    outline() {
      const items = []
      if (this.paper?.abstract) {
        items.push({ id: 'abstract', label: 'Abstract', level: 0 })
      }
      if (this.analysisReady) {
        items.push({ id: 'analysis', label: 'AI Analysis', level: 0 })
        for (const key of Object.keys(this.parsedAnalysis)) {
          items.push({ id: 'analysis-' + key, label: key, level: 1 })
        }
      } else {
        items.push({ id: 'analysis', label: 'AI Analysis', level: 0 })
      }
      if (this.paper) {
        items.push({ id: 'citation-tree', label: 'Citation Tree', level: 0 })
      }
      if (this.pdfAvailable) {
        items.push({ id: 'pdf-viewer', label: 'PDF Preview', level: 0 })
      }
      return items
    },
  },
  watch: {
    '$route.params.id': {
      immediate: true,
      handler() {
        this.fetchPaper()
      },
    },
  },
  methods: {
    async fetchPaper() {
      const id = this.$route.params.id
      try {
        const res = await fetch(`/api/papers/${id}`)
        if (!res.ok) {
          this.paper = null
          return
        }
        const data = await res.json()
        this.paper = data.paper
        this.pdfAvailable = data.pdf_available
        this.fetchCitations()
        this.fetchAnalysis()
      } catch (err) {
        console.error('Failed to fetch paper detail:', err)
        this.paper = null
      }
    },
    async fetchCitations() {
      const id = this.$route.params.id
      try {
        const res = await fetch(`/api/papers/${id}/citations`)
        if (res.ok) {
          const data = await res.json()
          this.references = data.references || []
          this.citations = data.citations || []
          this.refShowCount = this.VISIBLE_COUNT
          this.citShowCount = this.VISIBLE_COUNT
        }
      } catch (err) {
        console.error('Failed to fetch citation data:', err)
      }
    },
    async fetchAnalysis() {
      const id = this.$route.params.id
      this.analysis = null
      this.analysisOpen = {}
      try {
        const res = await fetch(`/api/papers/${id}/analysis`)
        if (res.ok) {
          const data = await res.json()
          this.analysis = data.analysis
          const source = this._getAnalysisSource()
          if (source) {
            const open = {}
            for (const key of Object.keys(source)) {
              open[key] = true
            }
            this.analysisOpen = open
          }
        }
      } catch (err) {
        console.error('Failed to fetch analysis:', err)
      }
    },
    _analysisIsEmpty(analysis) {
      try {
        const s = JSON.stringify(analysis)
        return !s || s === '{}' || s === '{"raw":""}' || s === '{"raw":"{}"}'
      } catch {
        return false
      }
    },
    _reorderAnalysisSection(_, content) {
      return this._reorderRecursive(content)
    },
    _reorderRecursive(content) {
      if (Array.isArray(content)) {
        return content.map(item => this._reorderObj(item))
      }
      if (typeof content === 'object' && content !== null) {
        const result = {}
        for (const [k, v] of Object.entries(content)) {
          result[k] = this._reorderRecursive(v)
        }
        return result
      }
      return content
    },
    _reorderObj(item) {
      if (typeof item !== 'object' || item === null || Array.isArray(item)) return item
      const ordered = {}
      if (item['模块名称']) ordered['模块名称'] = item['模块名称']
      for (const [k, v] of Object.entries(item)) {
        if (!(k in ordered)) ordered[k] = v
      }
      return ordered
    },
    _getAnalysisSource() {
      if (!this.analysis) return null
      // Format A: raw key contains an escaped JSON string
      if (this.analysis.raw) {
        try {
          return JSON.parse(this.analysis.raw)
        } catch {
          return null
        }
      }
      // Format B: top-level keys are the analysis sections directly
      return this.analysis
    },
    toggleAnalysis(key) {
      this.analysisOpen[key] = !this.analysisOpen[key]
    },
    expandAllAnalysis() {
      for (const key of Object.keys(this.analysisOpen)) {
        this.analysisOpen[key] = true
      }
    },
    collapseAllAnalysis() {
      for (const key of Object.keys(this.analysisOpen)) {
        this.analysisOpen[key] = false
      }
    },
    showMoreRefs() {
      this.refShowCount = Math.min(this.refShowCount + this.MORE_STEP, this.references.length)
    },
    showAllRefs() {
      this.refShowCount = this.references.length
    },
    collapseRefs() {
      this.refShowCount = this.VISIBLE_COUNT
    },
    showMoreCits() {
      this.citShowCount = Math.min(this.citShowCount + this.MORE_STEP, this.citations.length)
    },
    showAllCits() {
      this.citShowCount = this.citations.length
    },
    collapseCits() {
      this.citShowCount = this.VISIBLE_COUNT
    },
    goToPaper(id) {
      this.$router.push(`/paper/${id}`)
    },
    goToCite(entry) {
      if (entry.local_id) {
        this.$router.push(`/paper/${entry.local_id}`)
      } else if (entry.paper_id) {
        window.open(entry.paper_id, '_blank')
      }
    },
    getAuthorList(authors) {
      if (!authors) return []
      return authors.split(',').filter((a) => a.trim())
    },
    scrollToSection(id) {
      // Collapse all previously auto-expanded sections
      for (const key of Object.keys(this.autoExpandedSections)) {
        this.analysisOpen[key] = false
        delete this.autoExpandedSections[key]
      }
      // Auto-expand target analysis sub-section if collapsed
      if (id.startsWith('analysis-')) {
        const key = id.replace('analysis-', '')
        if (this.analysisOpen[key] === false) {
          this.analysisOpen[key] = true
          this.autoExpandedSections[key] = true
        }
      }
      // Wait for DOM reflow after collapse/expand, then scroll to correct position
      this.$nextTick(() => {
        const el = document.getElementById('section-' + id)
        if (el) {
          el.scrollIntoView({ behavior: 'smooth', block: 'start' })
        }
        this.activeSection = id
      })
    },
    _onOutlineScroll() {
      if (this._scrollRaf) return
      this._scrollRaf = requestAnimationFrame(() => {
        this._scrollRaf = null
        const items = this.outline
        if (items.length === 0) return
        const scrollTop = window.scrollY + 120
        let active = items[0].id
        for (const item of items) {
          const el = document.getElementById('section-' + item.id)
          if (el && el.offsetTop <= scrollTop) {
            active = item.id
          }
        }
        this.activeSection = active
      })
    },
  },
  mounted() {
    window.addEventListener('scroll', this._onOutlineScroll, { passive: true })
  },
  updated() {
    this._onOutlineScroll()
  },
  beforeUnmount() {
    window.removeEventListener('scroll', this._onOutlineScroll)
    if (this._scrollRaf) {
      cancelAnimationFrame(this._scrollRaf)
      this._scrollRaf = null
    }
  },
}
</script>
