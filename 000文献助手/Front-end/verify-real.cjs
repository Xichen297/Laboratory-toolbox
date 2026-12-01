// 真实 RAG 全链路浏览器验证（临时脚本，验证后可删）
const { chromium } = require('playwright')

const BASE = 'http://localhost:5173/'
const SHOT_DIR = __dirname + '/.verify-shots'

async function main() {
  const fs = require('fs')
  fs.mkdirSync(SHOT_DIR, { recursive: true })
  const browser = await chromium.launch({ headless: true, channel: 'msedge' })
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
  const errors = []
  page.on('pageerror', (e) => errors.push('pageerror: ' + e.message))

  const results = []
  const check = async (name, fn) => {
    try {
      await fn()
      results.push(`[PASS] ${name}`)
    } catch (e) {
      results.push(`[FAIL] ${name}: ${e.message}`)
    }
  }

  await page.goto(BASE, { waitUntil: 'networkidle' })
  // 关闭首次欢迎遮罩
  const overlay = page.locator('.welcome-overlay')
  if (await overlay.isVisible()) {
    await overlay.locator('.welcome-btn').click()
    await page.waitForTimeout(400)
  }

  // 1. 通过 vite 代理检查后端健康接口（验证 /api 代理链路）
  await check('vite 代理连通 RAG 健康接口', async () => {
    const health = await page.evaluate(async () => {
      const resp = await fetch('/api/chat/rag/health')
      return resp.json()
    })
    if (health.ready !== true) throw new Error(JSON.stringify(health))
    if (!health.llm) throw new Error('缺少 llm 信息')
    console.log('   RAG 后端信息:', JSON.stringify(health))
  })

  // 2. 打开对话窗口
  await page.click('.ai-chat-fab')
  await page.waitForSelector('.ai-chat-window', { timeout: 5000 })

  // 3. 发送问题 → 真实 RAG 回答（首次调用需等待模型 encode + DeepSeek 生成，放宽超时）
  await page.fill('.ai-chat-textarea', '帮我找一下大模型推理优化相关论文')
  await page.click('.ai-chat-send')
  await check('用户消息出现', async () => {
    await page.waitForSelector('.ai-chat-msg--user', { timeout: 8000 })
  })
  const typingStart = Date.now()
  await check('真实回答返回（含 Markdown 渲染）', async () => {
    await page.waitForFunction(
      () => document.querySelectorAll('.ai-chat-msg--assistant').length >= 2,
      { timeout: 180000 },
    )
    const html = await page.locator('.ai-chat-msg--assistant .ai-chat-md').last().innerHTML()
    if (!html.includes('<p>') && !html.includes('<h')) throw new Error('回答未渲染成 Markdown')
  })
  const answerCost = ((Date.now() - typingStart) / 1000).toFixed(1)
  console.log(`   ⏱ 回答耗时 ${answerCost}s`)

  // 4. 参考文献区（真实检索结果）
  await check('真实参考文献引用区（含标题与一句话总结）', async () => {
    const toggle = page.locator('.ai-chat-sources-toggle')
    await toggle.first().waitFor({ timeout: 15000 })
    const label = await toggle.first().innerText()
    if (!label.includes('参考文献')) throw new Error(`标签=${label}`)
    await toggle.first().click()
    const titles = await page.locator('.ai-chat-source-title').allInnerTexts()
    if (titles.length < 1) throw new Error('引用列表为空')
    const hasLLMPaper = titles.some((t) => t.includes('Accuracy Is Speed'))
    if (!hasLLMPaper) throw new Error('未检索到最相关论文: ' + titles.join(' | '))
    const content = await page.locator('.ai-chat-source-content').first().innerText()
    if (content.length < 20) throw new Error('一句话总结过短')
  })
  await page.screenshot({ path: `${SHOT_DIR}/7-real-answer.png` })

  // 5. 再次提问（验证管道已加载，二次响应更快）
  await page.fill('.ai-chat-textarea', '有哪些研究分布式训练系统的文献？')
  await page.click('.ai-chat-send')
  const t2 = Date.now()
  await check('第二轮问答正常', async () => {
    await page.waitForFunction(
      () => document.querySelectorAll('.ai-chat-msg--assistant').length >= 3,
      { timeout: 180000 },
    )
    // 等第二轮回答完整出现（typing 消失）
    await page.waitForFunction(
      () => document.querySelectorAll('.ai-chat-typing').length === 0,
      { timeout: 60000 },
    )
  })
  console.log(`   ⏱ 第二轮耗时 ${((Date.now() - t2) / 1000).toFixed(1)}s`)

  await browser.close()
  console.log(results.join('\n'))
  console.log(errors.length ? '\n页面错误:\n' + errors.join('\n') : '\n无页面 JS 错误')
  process.exit(errors.length ? 2 : 0)
}

main().catch((e) => {
  console.error('脚本异常:', e)
  process.exit(1)
})
