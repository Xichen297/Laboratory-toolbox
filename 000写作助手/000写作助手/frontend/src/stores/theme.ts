import { defineStore } from 'pinia'

export type ThemeName = 'light' | 'dark' | 'hc'

function storedTheme(): ThemeName {
  const t = localStorage.getItem('theme')
  return t === 'light' || t === 'dark' || t === 'hc' ? t : 'dark'
}

export const useThemeStore = defineStore('theme', {
  state: () => ({
    theme: storedTheme(),
  }),

  actions: {
    setTheme(theme: ThemeName) {
      this.theme = theme
      this.apply()
    },

    apply() {
      const root = document.documentElement
      root.classList.toggle('dark', this.theme !== 'light')
      root.classList.toggle('hc', this.theme === 'hc')
      localStorage.setItem('theme', this.theme)
    },
  },
})
