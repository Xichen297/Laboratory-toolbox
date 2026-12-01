export interface PaperTemplate {
  id: string
  label: string
  filename: string
  description: string
  content: string
}

const IEEE_TEX = `\\documentclass[conference]{IEEEtran}
\\usepackage{cite}
\\usepackage{amsmath,amssymb,amsfonts}
\\usepackage{graphicx}
\\usepackage{textcomp}
\\usepackage{xcolor}

\\begin{document}

\\title{Your Paper Title}

\\author{\\IEEEauthorblockN{Author Name}
\\IEEEauthorblockA{School of Communication Engineering\\\\
City, Country\\\\
Email: author@example.com}}

\\maketitle

\\begin{abstract}
Write your abstract here. This template follows the IEEE conference format.
\\end{abstract}

\\begin{IEEEkeywords}
keyword1, keyword2, keyword3
\\end{IEEEkeywords}

\\section{Introduction}
\\label{sec:introduction}
Write your introduction here.

\\section{System Model}
\\label{sec:system-model}

\\section{Methodology}
\\label{sec:methodology}

\\section{Experiments}
\\label{sec:experiments}

\\section{Conclusion}
\\label{sec:conclusion}

\\bibliographystyle{IEEEtran}
\\bibliography{reference}

\\end{document}
`

const MARKDOWN_TEMPLATE = `# Paper Title

## Abstract

Write your abstract here.

## 1. Introduction

- Background
- Related work
- Contributions

## 2. Methodology

### System Model

### Algorithm Design

## 3. Experiments

### Setup

### Results

## 4. Conclusion

## References

- [@Ngo2017] Cell-Free Massive MIMO
`

const CUSTOM_TEMPLATE = `# 自定义模板

## 简介

在此填写内容。
`

export const paperTemplates: PaperTemplate[] = [
  {
    id: 'ieee',
    label: 'IEEE 模板',
    filename: 'main.tex',
    description: 'IEEE 会议论文结构：main.tex + reference.bib + sections/ + figure/',
    content: IEEE_TEX,
  },
  {
    id: 'markdown',
    label: 'Markdown 模板',
    filename: 'paper.md',
    description: '通用 Markdown 论文结构，含引言 / 方法 / 实验 / 结论',
    content: MARKDOWN_TEMPLATE,
  },
  {
    id: 'custom',
    label: '自定义模板',
    filename: 'paper.md',
    description: '空白骨架，自行构建内容',
    content: CUSTOM_TEMPLATE,
  },
]
