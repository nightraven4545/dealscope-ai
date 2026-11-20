import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { chromium } from 'playwright-core'

const webUrl = process.env.WEB_URL || 'http://localhost:5173'
const companyRoute = '**/api/v1/companies'
let browser

before(async () => {
  browser = await chromium.launch(process.env.CHROME_BIN
    ? { executablePath: process.env.CHROME_BIN }
    : { channel: 'chrome' })
})
after(async () => { await browser?.close() })

test('live API companies match the fictional companies displayed in the browser', async t => {
  const page = await browser.newPage({ viewport: { width: 1366, height: 768 } })
  t.after(() => page.close())
  const [response] = await Promise.all([page.waitForResponse(companyRoute), page.goto(webUrl)])
  assert.equal(response.status(), 200)
  const data = await response.json()
  assert.equal(data.dataset_mode, 'fixture')
  assert.equal(data.total, 2)
  assert.deepEqual(data.items.map(company => company.ticker), ['FXA', 'FXB'])
  await page.getByRole('heading', { name: 'Fictional companies' }).waitFor()
  await page.getByText('fixture', { exact: true }).waitFor()
  await page.getByText(data.snapshot_date, { exact: true }).first().waitFor()
  const rows = page.getByRole('table', { name: 'Fictional companies' }).locator('tbody tr')
  assert.equal(await rows.count(), 2)
  for (const [index, company] of data.items.entries()) {
    assert.equal(await rows.nth(index).getByRole('rowheader').textContent(), company.name)
    assert.deepEqual(await rows.nth(index).getByRole('cell').allTextContents(),
      [company.ticker, String(company.filing_count), company.latest_filed_date ?? 'Unavailable'])
  }
  for (const width of [1366, 375]) {
    await page.setViewportSize({ width, height: 768 })
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
      `Company list overflows the ${width}px viewport`)
  }
})

test('isolated loading, API failure, keyboard retry and published empty state', { timeout: 30000 }, async t => {
  const page = await browser.newPage({ viewport: { width: 375, height: 700 } })
  t.after(() => page.close())
  const firstRequest = Promise.withResolvers()
  await page.route(companyRoute, route => firstRequest.resolve(route), { times: 1 })
  await page.goto(webUrl)
  const route = await firstRequest.promise
  await page.getByRole('status').filter({ hasText: 'Loading companies…' }).waitFor()
  await route.fulfill({ status: 503, json: { error: { code: 'dataset_unavailable',
    message: 'No published snapshot.', request_id: 'fixture-smoke-request', details: [] } } })
  await page.getByRole('alert').getByText(/fixture-smoke-request/).waitFor()
  await page.route(companyRoute, route => route.fulfill({ json: { dataset_mode: 'fixture',
    snapshot_id: 'fixture-smoke-empty', snapshot_date: '2026-11-20', total: 0,
    limit: 25, offset: 0, items: [] } }))
  await page.keyboard.press('Tab')
  const retry = page.getByRole('button', { name: 'Retry' })
  assert.equal(await retry.evaluate(button => button === document.activeElement), true)
  await page.keyboard.press('Enter')
  await page.getByRole('status').filter({ hasText: 'This snapshot contains no companies.' }).waitFor()
  assert.equal(await page.getByRole('row').count(), 0)
})
