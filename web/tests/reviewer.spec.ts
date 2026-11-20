import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { createHash } from 'node:crypto'
import { mkdir, readFile } from 'node:fs/promises'
import path from 'node:path'
import { chromium, type Browser, type Page } from 'playwright-core'
import { createServer, type ViteDevServer } from 'vite'
import { contextOptions, launchOptions } from '../playwright.config.ts'
import type { Answer, BriefData, Panel, Risk } from '../src/api.ts'

const sec = !process.env.REVIEWER_FIXTURE_API
const api = sec ? 'http://127.0.0.1:8001' : process.env.REVIEWER_FIXTURE_API!
const snapshot = sec ? 'sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361' : process.env.REVIEWER_SNAPSHOT
const inventory = 'What inventory does the fixture company hold?'
const quote = 'The fixture company holds spare parts.'
let browser: Browser, server: ViteDevServer, base: string
before(async () => {
  const ready = await fetch(api + '/api/v1/ready').then(r => r.json())
  assert.equal(ready.dataset_mode, sec ? 'sec' : 'fixture')
  assert.equal(ready.snapshot_id, snapshot)
  if (!sec) {
    assert.ok(!['8000', '8001'].includes(new URL(api).port))
    assert.notEqual(snapshot, 'fx-v1')
  }
  server = await createServer({
    root: process.cwd(), logLevel: 'error',
    define: { 'import.meta.env.VITE_API_ORIGIN': '""' },
    server: { host: '127.0.0.1', port: 0, open: false, proxy: { '/api/v1': { target: api } } },
  })
  await server.listen()
  base = server.resolvedUrls!.local[0]
  browser = await chromium.launch(launchOptions)
})
after(async () => { await browser?.close(); await server?.close() })

async function open(t: {after: (fn: () => Promise<void>) => void}) {
  const context = await browser.newContext(contextOptions)
  t.after(() => context.close())
  await context.route('**/*', async route => {
    if (new URL(route.request().url()).origin !== new URL(base).origin) return route.abort()
    return route.continue()
  })
  const page = await context.newPage()
  page.setDefaultTimeout(7000)
  const errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  t.after(async () => { assert.deepEqual(errors, []) })
  await page.goto(base)
  await page.getByRole('heading', {name: sec ? 'Companies' : 'Fictional companies', exact: true}).waitFor()
  return page
}
async function capture(page: Page, name: string) {
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, name + ' overflows')
  const directory = process.env.M5_SCREENSHOT_DIR
  if (directory) {
    await mkdir(directory, { recursive: true })
    await page.screenshot({ path: path.join(directory, (sec ? 'sec-' : 'fixture-') + name + '.png'), animations: 'disabled' })
  }
}
async function navigate(page: Page, name: string) {
  await page.getByRole('navigation').getByRole('link', {name, exact: true}).click()
}
async function ask(page: Page, question: string): Promise<Answer> {
  assert.ok(!sec, 'Review writes require the isolated fixture API')
  await page.getByLabel('Diligence question').fill(question)
  const [reply] = await Promise.all([page.waitForResponse(r => r.url().endsWith('/api/v1/questions')),
    page.getByRole('button', {name:'Search filings'}).click()])
  assert.equal(reply.status(), 200)
  return reply.json()
}

test('Demo timed fixture walkthrough', {timeout: 125000}, async t => {
  assert.ok(!sec && process.env.DEALSCOPE_TIMED_DEMO === '1')
  const page = await open(t)
  const started = performance.now()
  const cue = (seconds: number) => new Promise(resolve =>
    setTimeout(resolve, Math.max(0, seconds * 1000 - (performance.now() - started))))
  await page.getByRole('table', {name:'Fictional companies'}).waitFor()
  await cue(10)
  await navigate(page, 'Benchmarks')
  await page.getByRole('button', {name:'FXA FY2025 Gross margin', exact:true}).click()
  await page.getByRole('dialog').getByText('25.00%', {exact:true}).waitFor()
  assert.equal(await page.getByRole('dialog').getByText('Fictional fixture receipt').count(), 2)
  await cue(28)
  await page.keyboard.press('Escape')
  await navigate(page, 'Evidence')
  const result = await ask(page, inventory)
  assert.equal(result.retrieval_mode_used, 'keyword')
  await page.getByRole('button', {name:'Open pinned passage'}).click()
  await page.getByRole('dialog').getByText(quote, {exact:true}).waitFor()
  await cue(43)
  await page.keyboard.press('Escape')
  await page.getByRole('button', {name:'Accept', exact:true}).click()
  await page.getByText('accepted', {exact:true}).waitFor()
  const question = 'Can management provide the unpublished customer spreadsheet?'
  assert.equal((await ask(page, question)).status,'insufficient_evidence')
  await cue(55)
  await navigate(page,'Risks')
  await page.getByRole('button',{name:/customer concentration/i}).click()
  await page.getByText(/requires primary diligence/i).first().waitFor()
  await cue(68)
  await navigate(page,'Brief')
  await page.getByRole('heading',{name:quote}).waitFor()
  await page.getByRole('listitem').filter({hasText:question}).waitFor()
  const [file] = await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:'Export JSON'}).click()])
  assert.ok(file.suggestedFilename().endsWith('brief.json'))
  await cue(90)
  console.log('Timed five-screen replay seconds', ((performance.now() - started) / 1000).toFixed(2))
})

test('Fixture overview, financial receipts, missing data and keyboard dismissal', async t => {
  assert.ok(!sec)
  const page = await open(t)
  await page.getByText('Financial cells').getByText(/\d+ \/ \d+/).waitFor()
  await page.getByText('Snapshot details').click()
  await page.locator('.snapshot').getByText(snapshot!, {exact: true}).waitFor()
  await capture(page, 'overview')
  await navigate(page, 'Benchmarks')
  const cell = page.getByRole('button', {name:'FXA FY2025 Gross margin', exact:true})
  await cell.focus(); await page.keyboard.press('Enter')
  const drawer = page.getByRole('dialog', {name:'Financial cell'})
  await drawer.getByText('25.00%', {exact:true}).waitFor()
  await drawer.getByText('2025-01-01 to 2025-12-31').first().waitFor()
  await drawer.getByText('100 × gross profit / revenue', {exact:true}).waitFor()
  assert.deepEqual(await drawer.locator('.operands > li > b').allTextContents(), ['gross profit','revenue'])
  assert.equal(await drawer.getByText('Fictional fixture receipt', {exact:true}).count(), 2)
  assert.equal(await drawer.getByRole('link').count(), 0)
  assert.equal(await drawer.getByRole('button', {name:'Close'}).evaluate(el => el === document.activeElement), true)
  await capture(page, 'benchmark-receipt')
  for (let i = 0; i < 6; i++) {
    await page.keyboard.press('Tab')
    assert.equal(await page.evaluate(() => !document.activeElement || document.activeElement === document.body
      || !!document.activeElement.closest('dialog')), true)
  }
  await page.keyboard.press('Escape')
  await drawer.waitFor({state:'hidden'})
  assert.equal(await cell.evaluate(el => el === document.activeElement), true)
  await page.getByRole('combobox', {name:'Fiscal year', exact:true}).selectOption('2023')
  await page.getByRole('button', {name:'FXA FY2023 Revenue growth, YoY'}).click()
  await drawer.getByText('Missing value · missing operand').waitFor()
  await drawer.getByText('missing period', {exact:true}).first().waitFor()
})

test('Fixture evidence, pinned source, review decisions, local notes and abstention', async t => {
  assert.ok(!sec)
  const page = await open(t)
  await navigate(page, 'Brief')
  await page.getByText('No accepted findings.').waitFor()
  assert.equal(await page.getByRole('button', {name:'Copy brief'}).isDisabled(), true)
  await navigate(page, 'Evidence')
  await page.getByLabel('Retrieval', {exact:true}).selectOption('vector')
  const answer = await ask(page, inventory)
  assert.equal(answer.retrieval_mode_used, 'keyword')
  await page.getByText('Embedding unavailable. Retrieval fell back to keyword.').waitFor()
  await page.getByText('Retrieval used').getByText('keyword').waitFor()
  const [pinned] = await Promise.all([page.waitForResponse(r => r.url().endsWith(answer.sources[0].href)),
    page.getByRole('button', {name:'Open pinned passage'}).click()])
  assert.equal((await pinned.json()).excerpt, quote)
  await page.getByRole('dialog').getByText(quote, {exact:true}).waitFor()
  await capture(page, 'pinned-passage')
  await page.keyboard.press('Escape')
  // A conflicting locator can accompany the same chunk ID and text.
  await page.route(url => url.pathname + url.search === answer.sources[0].href, async route => {
    const response = await route.fetch()
    const p = await response.json()
    await route.fulfill({json:{...p,start_offset:p.start_offset + 1}})
  }, {times:1})
  const [conflict] = await Promise.all([page.waitForResponse(r => r.url().endsWith(answer.sources[0].href)),
    page.getByRole('button', {name:'Open pinned passage'}).click()])
  assert.equal((await conflict.json()).start_offset, answer.sources[0].start_offset + 1)
  await page.getByRole('dialog').getByRole('alert').filter({hasText:'The pinned passage differs from the cited source.'}).waitFor()
  await page.keyboard.press('Escape')
  await page.getByRole('button', {name:'Accept', exact:true}).click()
  await page.getByText('accepted', {exact:true}).waitFor()
  await capture(page, 'evidence')
  await navigate(page, 'Brief')
  await page.getByRole('heading', {name:quote}).waitFor()
  const [replayed] = await Promise.all([page.waitForResponse(r => r.url().endsWith(answer.sources[0].href)),
    page.getByRole('button', {name:'Citation · ' + answer.sources[0].chunk_id}).click()])
  assert.equal((await replayed.json()).excerpt, quote)
  await page.keyboard.press('Escape')
  await page.getByLabel('Reviewer notes').fill('Review the fixture inventory record.')
  await page.getByLabel('Company', {exact:true}).selectOption('FXB')
  await page.getByText('No accepted findings.').waitFor()
  assert.equal(await page.getByLabel('Reviewer notes').inputValue(), '')
  await page.getByLabel('Company', {exact:true}).selectOption('FXA')
  await page.reload()
  assert.equal(await page.getByLabel('Reviewer notes').inputValue(), 'Review the fixture inventory record.')
  assert.equal(await page.evaluate(key => localStorage.getItem(key), JSON.stringify(['dealscope.notes','fixture',snapshot,'FXA'])), 'Review the fixture inventory record.')
  await navigate(page, 'Evidence')
  const second = await ask(page, inventory)
  await page.getByRole('button', {name:'Reject'}).click()
  await page.getByText('rejected', {exact:true}).waitFor()
  const privateQuestion = 'Can you provide the unpublished customer spreadsheet?'
  const none = await ask(page, privateQuestion)
  assert.equal(none.status, 'insufficient_evidence')
  await page.getByRole('heading', {name:'insufficient evidence'}).waitFor()
  await page.getByText(none.suggested_question!, {exact:false}).waitFor()
  await navigate(page, 'Brief')
  await page.getByRole('listitem').filter({hasText:privateQuestion}).waitFor()
  const [fresh] = await Promise.all([page.waitForResponse('**/api/v1/brief?company=FXA'),
    page.getByRole('button', {name:'Copy brief'}).click()])
  const brief: BriefData = await fresh.json()
  await page.getByText('Brief copied.').waitFor()
  const copied = JSON.parse(await page.evaluate(() => navigator.clipboard.readText()))
  assert.deepEqual(copied.source_log, brief.source_log)
  assert.deepEqual(copied.limitations, brief.limitations)
  assert.equal(copied.reviewer_notes.text, 'Review the fixture inventory record.')
  assert.deepEqual(copied.findings.map((f: {finding_id: string}) => f.finding_id), [answer.sources[0].finding_id])
  assert.notEqual(answer.sources[0].finding_id, second.sources[0].finding_id)
  await capture(page, 'brief')

  // The already-rendered export button must obey a newer decision in another session.
  const changed = await page.request.patch(base + 'api/v1/findings/' + answer.sources[0].finding_id, {data:{review_status:'rejected'}})
  assert.equal(changed.status(), 200)
  let downloads = 0
  page.on('download', () => downloads++)
  await page.getByRole('button', {name:'Export JSON'}).click()
  await page.getByText('Export blocked after checking the latest brief.').waitFor()
  assert.equal(await page.getByRole('button', {name:'Copy brief'}).isDisabled(), true)
  assert.equal(downloads, 0)
})

test('Fixture numerical claim with a test-only synthesis stub exports all ordered receipts', async t => {
  assert.ok(!sec)
  const page = await open(t)
  await navigate(page, 'Evidence')
  await page.getByLabel('Answer mode').selectOption('synthesize')
  const answer = await ask(page, 'gross margin')
  const [claim] = answer.claims
  assert.equal(claim.metric_evidence?.formula_id, 'gross_margin')
  const article = page.getByRole('article').filter({has:page.getByRole('heading', {name:claim.text})})
  await article.getByRole('button', {name:'Citation · ' + claim.citation_ids[0]}).click()
  await page.getByRole('dialog').getByText(claim.supports[0].quote, {exact:true}).waitFor()
  await page.keyboard.press('Escape')
  await article.getByRole('button', {name:'Accept'}).click()
  await article.getByText('accepted', {exact:true}).waitFor()
  await navigate(page, 'Brief')
  await page.getByRole('heading', {name:claim.text}).waitFor()
  const [response,download] = await Promise.all([page.waitForResponse('**/api/v1/brief?company=FXA'),
    page.waitForEvent('download'), page.getByRole('button', {name:'Export JSON'}).click()])
  const brief: BriefData = await response.json()
  const output = JSON.parse(await readFile((await download.path())!, 'utf8'))
  assert.equal(output.snapshot_id, snapshot)
  const m = output.findings.find((f: {finding_id:string}) => f.finding_id === claim.finding_id).metric_evidence
  assert.equal(m.formula, '100 × gross profit / revenue')
  assert.equal(m.formula_id, 'gross_margin')
  assert.deepEqual(m.operands, claim.metric_evidence!.operands)
  assert.deepEqual(m.operands.map((op: {role:string}) => op.role), ['gross_profit','revenue'])
  assert.deepEqual(output.facts, brief.facts)
  for (const op of m.operands) {
    assert.equal(output.facts[op.fact_id].statement_reference.reconciliation_status, 'matched')
    assert.ok(output.facts[op.fact_id].artifact_sha256 && output.facts[op.fact_id].json_pointer)
  }
  await page.getByText('Formula and operands').click()
  await capture(page, 'numeric-brief-test-provider')
})

test('Fixture disclosure gaps retain both years and the missing-source reasons', async t => {
  const page = await open(t)
  await navigate(page, 'Risks')
  const table = page.getByRole('table', {name:'Risk disclosures'})
  await table.waitFor()
  assert.equal(await table.locator('tbody tr').count(), 8)
  await table.getByRole('button', {name:/customer concentration/}).click()
  await page.getByRole('heading',{name:'FY2024'}).waitFor()
  await page.getByRole('heading',{name:'FY2025'}).waitFor()
  await page.getByText('requires primary diligence', {exact:true}).first().waitFor()
  await page.getByText('missing source', {exact:true}).first().waitFor()
  await page.getByText('no supporting passage', {exact:true}).first().waitFor()
  await capture(page, 'risk-gaps')
})

test('Fixture handles a delayed risk read, a service error, a changed snapshot and an empty register', async t => {
  const page = await open(t)
  const url = '**/api/v1/risks?company=FXA'
  const release = Promise.withResolvers<void>()
  await page.route(url, async route => {
    await release.promise
    await route.fulfill({status:503, json:{error:{message:'Risk sources unavailable.', request_id:'risk-state-check'}}})
  }, {times:1})
  await navigate(page, 'Risks')
  await page.getByRole('status').filter({hasText:'Loading risk register…'}).waitFor()
  release.resolve()
  await page.getByRole('alert').filter({hasText:'risk-state-check'}).waitFor()
  await page.route(url, route => route.fulfill({json:{
    dataset_mode:'fixture', snapshot_id:'different-test-snapshot', snapshot_date:'2026-11-20', items:[],
  }}), {times:1})
  await page.getByRole('button',{name:'Retry'}).click()
  await page.getByRole('alert').filter({hasText:'active snapshot changed'}).waitFor()
  await page.route(url, async route => {
    const live = await route.fetch()
    await route.fulfill({json:{...await live.json(), items:[]}})
  }, {times:1})
  await page.getByRole('button',{name:'Retry'}).click()
  await page.getByText('No risk categories available.').waitFor()
})

test('SEC retained MSC cell opens its canonical filing and both risk excerpts replay', async t => {
  assert.ok(sec)
  const page = await open(t)
  await page.getByLabel('Company', {exact:true}).selectOption('MSM')
  await page.getByRole('table',{name:'Filing coverage'}).getByText('2025-08-30').waitFor()
  await capture(page, 'overview')
  const [reply] = await Promise.all([page.waitForResponse('**/api/v1/benchmarks'), navigate(page,'Benchmarks')])
  const panel: Panel = await reply.json()
  assert.equal(panel.snapshot_id, snapshot)
  const row = panel.rows.find(row => row.ticker === 'MSM' && row.fiscal_year === 2025)!
  const cell = row.cells.find(c => c.metric === 'fcf_proxy')!
  assert.equal(cell.value, '240877000')
  const fact = panel.facts[cell.operands[0].fact_id!]
  await page.getByRole('button', {name:'MSM FY2025 FCF proxy'}).click()
  const drawer = page.getByRole('dialog')
  await drawer.getByText('240,877,000 USD', {exact:true}).waitFor()
  await drawer.getByText('2024-09-01 to 2025-08-30').first().waitFor()
  await capture(page, 'benchmark-receipt')
  const canonical = 'https://www.sec.gov/Archives/edgar/data/1003078/000100307825000123/msm-20250830.htm'
  const link = drawer.getByRole('link', {name:'Open SEC filing'}).first()
  assert.equal(await link.getAttribute('href'), canonical)
  assert.equal(fact.canonical_url, canonical)
  const hash = String(fact.statement_reference.filing_sha256)
  assert.match(hash, /^[a-f0-9]{64}$/)
  const html = await readFile(path.resolve('../data/raw/sec', hash))
  assert.equal(createHash('sha256').update(html).digest('hex'), hash)
  // Open the real URL offline using the exact SEC HTML already pinned by this receipt.
  await page.context().route(canonical, route => route.fulfill({body:html, contentType:'text/html'}))
  const [filing] = await Promise.all([page.waitForEvent('popup'), link.click()])
  await filing.waitForLoadState('domcontentloaded')
  assert.equal(filing.url(), canonical)
  assert.match(await filing.locator('body').innerText(), /CONSOLIDATED STATEMENTS OF CASH FLOWS/i)
  await filing.close()
  await page.keyboard.press('Escape')
  const [riskResponse] = await Promise.all([page.waitForResponse('**/api/v1/risks?company=MSM'), navigate(page,'Risks')])
  const risks: Risk = await riskResponse.json()
  assert.equal(risks.items.length, 8)
  const item = risks.items.find(r => r.wording_change === 'different_wording')!
  const category = item.risk.replaceAll('_',' ')
  await page.getByRole('button',{name: new RegExp(category)}).click()
  for (const p of item.periods) {
    const section = page.locator('.period-grid section').filter({has:page.getByRole('heading',{name:'FY' + p.fiscal_year})})
    assert.equal(await section.locator('blockquote').textContent(), p.citations[0].quote)
    assert.ok(await section.locator('blockquote mark').textContent())
    const [replay] = await Promise.all([page.waitForResponse(r => r.url().endsWith(p.citations[0].href)),
      section.getByRole('button', {name:/Open cited excerpt/}).click()])
    assert.equal((await replay.json()).excerpt, p.citations[0].excerpt)
    await page.getByRole('dialog').locator('blockquote').waitFor()
    await page.keyboard.press('Escape')
  }
  await capture(page, 'risk-wording')
})
