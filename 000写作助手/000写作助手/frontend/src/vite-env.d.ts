/// <reference types="vite/client" />

declare module '*.vue' {
  import type { DefineComponent } from 'vue'
  const component: DefineComponent<Record<string, never>, Record<string, never>, unknown>
  export default component
}

declare module 'markdown-it-texmath' {
  import type MarkdownIt from 'markdown-it'
  import type katex from 'katex'

  interface TexmathOptions {
    engine: typeof katex
    delimiters: string
    katexOptions?: Record<string, unknown>
  }

  const texmath: {
    (md: MarkdownIt, options: TexmathOptions): void
    use: (md: MarkdownIt, options: TexmathOptions) => void
  }
  export default texmath
}
