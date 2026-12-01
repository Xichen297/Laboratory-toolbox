/**
 * 文献 RAG 智能助手 - 接口层
 *
 * 默认请求真实后端（POST /api/chat/rag，由 Back-end.py 提供，启动时自动加载 RAG）；
 * 如需回退到 mock 数据，设置环境变量 VITE_RAG_USE_MOCK=true 并重启 dev server。
 *
 * 真实接口约定（POST /api/chat/rag）：
 *   请求：{ "query": "用户问题", "conversation_id": null }
 *   返回：{
 *     "answer":  "模型回答（Markdown 文本）",
 *     "sources": [ { "title": "文献标题", "page": "页码", "content": "相关片段" } ]
 *   }
 *
 * 说明：
 *   - vite.config.ts 已配置 /api 代理到 http://127.0.0.1:6173（Back-end.py），
 *     前后端联调无需额外配置；
 *   - 也可通过环境变量 VITE_RAG_API_BASE 覆盖接口地址前缀。
 */

/** RAG 检索到的文献引用条目 */
export interface RagSource {
  title: string
  page?: string
  content: string
}

/** RAG 接口返回结构 */
export interface RagResponse {
  answer: string
  sources: RagSource[]
}

/** RAG 接口请求结构（conversation_id 预留多轮对话，当前固定 null） */
export interface RagRequest {
  query: string
  conversation_id: string | null
}

/** 对话消息（组件内部使用） */
export interface ChatMessageItem {
  id: number
  role: 'user' | 'assistant'
  content: string
  sources?: RagSource[]
  error?: boolean
}

// ============================
// 开关与配置
// ============================

/** true = 使用 mock 数据（调试用）；false/未设置 = 请求真实后端（默认） */
const USE_MOCK = (import.meta.env.VITE_RAG_USE_MOCK as string | undefined) === 'true'

/** 接口地址前缀：默认走 vite 代理 /api → http://127.0.0.1:6173（Back-end.py） */
const API_BASE = (import.meta.env.VITE_RAG_API_BASE as string | undefined) || '/api'

// ============================
// Mock 实现（预留阶段）
// ============================

const MOCK_ANSWER = `根据当前文献知识库的检索结果，关于 **大模型推理优化** 有以下相关研究：

### 核心结论

- 推理优化的重点在于**系统级指标**（延迟、吞吐、成本）与模型准确率的联合建模；
- 长上下文场景下，路由与调度策略对端到端延迟的影响显著。

### 相关文献

1. 《Accuracy Is Speed》提出 **TTCA** 指标与轻量级准确率感知路由（LAAR），通过提示特征（长度、语言）预测实例准确率，减少重试开销。

### 关键公式示例

$$TTCA = T_{first} + (1 - p_{correct}) \\times T_{retry}$$

### 实现要点

\`\`\`python
def routing(instance_scores: dict, query: str) -> str:
    """选择准确率与负载可接受的实例"""
    return max(instance_scores, key=lambda i: instance_scores[i])
\`\`\`

> 提示：以上为 Mock 回答，用于展示前端渲染效果；接入真实 RAG 后端后内容将来自知识库检索结果。`

const MOCK_SOURCES: RagSource[] = [
  {
    title: 'Accuracy Is Speed: Towards Long-Context-Aware Routing for Distributed LLM Serving',
    page: '1-12',
    content:
      '提出 TTCA（Time-to-Correct-Answer）指标与轻量级准确率感知路由 LAAR，将准确率纳入系统级性能目标。',
  },
  {
    title: 'LLM Inference Optimization Survey（示例文献）',
    page: '3',
    content: '系统梳理 KV Cache、PagedAttention、投机解码等推理优化技术路线。',
  },
]

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

async function mockRequestRagAnswer(payload: RagRequest): Promise<RagResponse> {
  // 模拟网络延迟，便于展示输入中/typing 动画
  await delay(900 + Math.random() * 600)
  // 根据问题内容轻微变化回答，体现交互反馈
  const prefix = payload.query.trim() ? '' : ''
  return {
    answer: prefix + MOCK_ANSWER,
    sources: MOCK_SOURCES,
  }
}

// ============================
// 真实接口实现（后端就绪后启用）
// ============================

async function realRequestRagAnswer(payload: RagRequest): Promise<RagResponse> {
  let resp: Response
  try {
    resp = await fetch(`${API_BASE}/chat/rag`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
  } catch (e) {
    throw new Error(`无法连接 RAG 后端服务：${e instanceof Error ? e.message : String(e)}`)
  }
  if (!resp.ok) {
    throw new Error(`RAG 接口返回错误（HTTP ${resp.status}）：${(await resp.text()).slice(0, 200)}`)
  }
  const data = (await resp.json()) as Partial<RagResponse>
  if (typeof data.answer !== 'string') {
    throw new Error('RAG 接口返回格式异常：缺少 answer 字段')
  }
  return {
    answer: data.answer,
    sources: Array.isArray(data.sources) ? data.sources : [],
  }
}

// ============================
// 对外入口
// ============================

/** 请求一次 RAG 问答，返回回答与检索引用 */
export async function requestRagAnswer(payload: RagRequest): Promise<RagResponse> {
  return USE_MOCK ? mockRequestRagAnswer(payload) : realRequestRagAnswer(payload)
}
