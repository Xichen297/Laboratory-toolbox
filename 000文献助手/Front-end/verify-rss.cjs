// RSS 订阅功能浏览器验证脚本（临时，验证后可删）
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

  // 1. 首页加载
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

  // 2. RSS 按钮存在（头部全局）
  await check('头部存在 RSS 按钮', async () => {
    const btn = page.locator('#rssBtn')
    await btn.waitFor({ timeout: 5000 })
    if ((await btn.textContent()).trim() !== '📡') throw new Error('按钮图标异常')
  })

  // 3. 点击按钮 → 弹窗打开
  await check('点击按钮打开弹窗', async () => {
    await page.locator('#rssBtn').click()
    await page.waitForSelector('.rss-modal', { timeout: 5000 })
  })

  // 4. 弹窗标题与 RSS 地址（来自后端 /api/rss/info，动态生成）
  await check('弹窗标题正确', async () => {
    const title = (await page.locator('.rss-title').textContent()).trim()
    if (!title.includes('每日论文RSS订阅')) throw new Error('标题异常: ' + title)
  })
  await check('RSS 地址来自后端', async () => {
    await page.waitForFunction(
      () => document.querySelector('.rss-url')?.value.includes('/rss/feed'),
      { timeout: 8000 },
    )
    const val = await page.locator('.rss-url').inputValue()
    if (!val.startsWith('http')) throw new Error('地址非完整 URL: ' + val)
    console.log('    RSS 地址:', val)
  })

  // 5. 复制按钮
  await check('复制按钮可用', async () => {
    const copyBtn = page.locator('.rss-action').first()
    await copyBtn.click()
    await page.waitForTimeout(500)
    const txt = (await copyBtn.textContent()).trim()
    if (!txt.includes('已复制')) throw new Error('未显示复制成功: ' + txt)
  })

  // 6. 打开链接指向 RSS 地址
  await check('打开RSS地址链接正确', async () => {
    const href = await page.locator('.rss-action-link').getAttribute('href')
    if (!href.endsWith('/rss/feed')) throw new Error('href 异常: ' + href)
  })

  // 7. 最近更新日期
  await check('显示最近更新日期', async () => {
    const txt = (await page.locator('.rss-update').textContent()).trim()
    if (!/\d{4}-\d{2}-\d{2}/.test(txt)) throw new Error('日期缺失: ' + txt)
  })

  // 8. 关闭弹窗
  await check('关闭弹窗', async () => {
    await page.locator('.rss-action-close').click()
    await page.waitForTimeout(400)
    if (await page.locator('.rss-modal').isVisible()) throw new Error('弹窗未关闭')
  })

  // 9. JS 错误检查
  await check('无 JS 报错', async () => {
    if (errors.length) throw new Error(errors.join(' | '))
  })

  // 截图存档
  await page.locator('#rssBtn').click()
  await page.waitForTimeout(800)
  await page.screenshot({ path: SHOT_DIR + '/rss-modal.png' })
  await page.locator('.rss-action-close').click()
  await page.waitForTimeout(300)
  await page.screenshot({ path: SHOT_DIR + '/rss-closed.png' })

  console.log(results.join('\n'))
  const failed = results.filter((r) => r.startsWith('[FAIL]')).length
  console.log(failed === 0 ? '\nALL PASS' : `\n${failed} FAILED`)
  await browser.close()
  process.exit(failed === 0 ? 0 : 1)
}

main().catch((e) => {
  console.error('脚本执行失败:', e)
  process.exit(1)
})
