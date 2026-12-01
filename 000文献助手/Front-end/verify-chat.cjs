// 文献智能助手浏览器验证脚本（临时，验证后可删）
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
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push('console.error: ' + m.text())
  })

  const results = []
  const check = async (name, fn) => {
    try {
      await fn()
      results.push(`[PASS] ${name}`)
    } catch (e) {
      results.push(`[FAIL] ${name}: ${e.message}`)
    }
  }

  // 1. 首页加载 + FAB 存在
  await page.goto(BASE, { waitUntil: 'networkidle' })
  await check('页面加载成功', async () => {
    await page.waitForSelector('.site-header', { timeout: 10000 })
  })
  // 关闭应用自带的首次访问欢迎遮罩（避免遮挡点击）
  await check('关闭首次欢迎遮罩', async () => {
    const overlay = page.locator('.welcome-overlay')
    if (await overlay.isVisible()) {
      await overlay.locator('.welcome-btn').click()
      await page.waitForTimeout(400)
    }
  })
  await check('悬浮按钮存在（全部页面可见）', async () => {
    await page.waitForSelector('.ai-chat-fab', { timeout: 5000 })
    const btn = await page.locator('.ai-chat-fab').count()
    if (btn !== 1) throw new Error(`FAB 数量=${btn}`)
  })
  await page.screenshot({ path: `${SHOT_DIR}/1-home-fab.png` })

  // 2. 打开窗口动画
  await check('点击后窗口展开', async () => {
    await page.click('.ai-chat-fab')
    await page.waitForSelector('.ai-chat-window', { timeout: 5000 })
    await page.waitForTimeout(600) // 等过渡动画结束
  })
  await check('窗口标题与状态', async () => {
    const title = await page.locator('.ai-chat-head-title').innerText()
    const status = await page.locator('.ai-chat-head-status').innerText()
    if (!title.includes('文献智能助手')) throw new Error(`标题=${title}`)
    if (!status.includes('基于 RAG 文献库')) throw new Error(`状态=${status}`)
  })
  await check('欢迎消息已渲染（Markdown 加粗/列表）', async () => {
    const md = page.locator('.ai-chat-md')
    await md.first().waitFor({ timeout: 5000 })
    const html = await md.first().innerHTML()
    if (!html.includes('<strong>')) throw new Error('未渲染 <strong>')
    if (!html.includes('<ul>')) throw new Error('未渲染 <ul>')
  })
  await page.screenshot({ path: `${SHOT_DIR}/2-window-open.png` })

  // 3. 发送消息 → typing 动画 → mock 回答
  await check('输入并发送消息', async () => {
    await page.fill('.ai-chat-textarea', '请帮我找大模型推理优化的论文')
    await page.click('.ai-chat-send')
  })
  await check('用户消息出现在右侧', async () => {
    await page.waitForSelector('.ai-chat-msg--user', { timeout: 5000 })
    const txt = await page.locator('.ai-chat-msg--user .ai-chat-msg-text').innerText()
    if (!txt.includes('大模型推理优化')) throw new Error(`用户消息=${txt}`)
  })
  await check('typing 加载动画出现', async () => {
    const typing = await page.locator('.ai-chat-typing').count()
    if (typing !== 1) throw new Error(`typing 元素=${typing}`)
  })
  await page.screenshot({ path: `${SHOT_DIR}/3-typing.png` })
  // 等待 mock 回答（900-1500ms）
  await check('AI 回答渲染（含代码块/公式/列表）', async () => {
    await page.waitForSelector('.ai-chat-msg--assistant .ai-chat-md', { timeout: 8000 })
    await page.waitForFunction(
      () => document.querySelectorAll('.ai-chat-msg--assistant').length >= 2,
      { timeout: 8000 },
    )
    const html = await page.locator('.ai-chat-msg--assistant .ai-chat-md').last().innerHTML()
    if (!html.includes('ai-chat-md-code')) throw new Error('未渲染代码块')
    if (!html.includes('ai-chat-md-math') && !html.includes('ai-chat-md-math-inline')) throw new Error('未渲染公式')
    if (!html.includes('<ol>') && !html.includes('<ul>')) throw new Error('未渲染列表')
    if (!html.includes('<blockquote>')) throw new Error('未渲染引用')
  })
  await check('typing 动画在回答后消失', async () => {
    const typing = await page.locator('.ai-chat-typing').count()
    if (typing !== 0) throw new Error('typing 未消失')
  })
  await check('参考文献引用区展示并可展开', async () => {
    const toggle = page.locator('.ai-chat-sources-toggle')
    await toggle.first().waitFor({ timeout: 3000 })
    const label = await toggle.first().innerText()
    if (!label.includes('参考文献')) throw new Error(`引用标签=${label}`)
    await toggle.first().click()
    const list = await page.locator('.ai-chat-sources-list').first().count()
    if (list !== 1) throw new Error('引用列表未展开')
    const pageChip = await page.locator('.ai-chat-source-page').first().innerText()
    if (!pageChip.startsWith('P')) throw new Error(`页码标签=${pageChip}`)
    // 收起
    await toggle.first().click()
  })
  await page.screenshot({ path: `${SHOT_DIR}/4-answer-sources.png` })

  // 4. 暗色主题下样式正常
  await check('暗色主题切换正常', async () => {
    await page.click('#themeToggle')
    await page.waitForTimeout(300)
    const theme = await page.evaluate(() => document.documentElement.getAttribute('data-theme'))
    if (theme !== 'dark') throw new Error(`data-theme=${theme}`)
    const bg = await page.evaluate(() => getComputedStyle(document.querySelector('.ai-chat-window')).backgroundColor)
    if (!bg) throw new Error('窗口背景为空')
  })
  await page.screenshot({ path: `${SHOT_DIR}/5-dark-mode.png` })

  // 5. 切换页面后助手仍存在
  await check('路由切换后助手仍然全局可见', async () => {
    await page.click('text=Browse Papers')
    await page.waitForTimeout(1200)
    const fab = await page.locator('.ai-chat-fab').count()
    if (fab !== 1) throw new Error('跳转后 FAB 消失')
  })
  await page.screenshot({ path: `${SHOT_DIR}/6-other-page.png` })

  // 6. 关闭窗口
  await check('关闭按钮收起窗口', async () => {
    await page.click('.ai-chat-fab')
    await page.waitForTimeout(500)
    const win = await page.locator('.ai-chat-window').count()
    if (win !== 0) throw new Error('窗口未关闭')
  })

  await browser.close()
  console.log(results.join('\n'))
  console.log(errors.length ? '\n页面错误:\n' + errors.join('\n') : '\n无页面 JS 错误')
  process.exit(errors.length ? 2 : 0)
}

main().catch((e) => {
  console.error('脚本异常:', e)
  process.exit(1)
})
