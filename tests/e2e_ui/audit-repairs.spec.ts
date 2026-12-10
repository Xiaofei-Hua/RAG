import { test, expect, type Page } from '@playwright/test'
import { screenshot, autoConfirmDialog } from './helpers'

async function exposeStore(page: Page) {
  await page.goto('/')
  await expect(page.getByTestId('chat-input')).toBeVisible()
  await page.evaluate(() => {
    const app = (document.querySelector('#app') as any).__vue_app__
    const provides = app._context.provides
    const pinia = Reflect.ownKeys(provides).map(key => provides[key]).find(value => value?._s instanceof Map)
    ;(window as any).__audit = { store: pinia._s.get('chat'), controllers: [], finished: [] }
  })
}

test('old stream events and finally cannot overwrite the new session', async ({ page }) => {
  await exposeStore(page)
  await page.evaluate(() => {
    const probe = (window as any).__audit
    window.fetch = async (_url, options) => {
      const index = probe.controllers.length
      options?.signal?.addEventListener('abort', () => { probe.aborted = true })
      return new Response(new ReadableStream({ start(controller) { probe.controllers[index] = controller } }))
    }
    probe.emit = (index: number, event: unknown, close = false) => {
      probe.controllers[index].enqueue(new TextEncoder().encode(`data: ${JSON.stringify(event)}\n\n`))
      if (close) probe.controllers[index].close()
    }
    void probe.store.sendMessageStream('old question').then(() => { probe.finished[0] = true })
  })
  await expect.poll(() => page.evaluate(() => (window as any).__audit.controllers.length)).toBe(1)
  await page.getByTestId('new-session').click()
  await page.evaluate(() => { void (window as any).__audit.store.sendMessageStream('new question') })
  await expect.poll(() => page.evaluate(() => (window as any).__audit.controllers.length)).toBe(2)
  await page.evaluate(() => {
    const p = (window as any).__audit
    p.emit(1, { type: 'token', content: 'new answer' })
    p.emit(0, { type: 'session', session_id: 'old-session' })
    p.emit(0, { type: 'token', content: 'OLD TOKEN' })
    p.emit(0, { type: 'error', message: 'OLD ERROR' })
    p.emit(0, { type: 'done', full_response: 'OLD OVERWRITE' }, true)
  })
  await expect.poll(() => page.evaluate(() => Boolean((window as any).__audit.finished[0]))).toBe(true)
  const state = await page.evaluate(() => {
    const p = (window as any).__audit
    return { aborted: p.aborted, streaming: p.store.isStreaming, sid: p.store.sessionId, error: p.store.error,
      messages: p.store.messages.map((message: any) => message.content) }
  })
  expect(state.aborted).toBe(true)
  expect(state.streaming).toBe(true)
  expect(state.sid).not.toBe('old-session')
  expect(state.error).toBeNull()
  expect(state.messages).toEqual(['new question', 'new answer'])
  await screenshot(page, 'audit-repairs', 'isolated-new-stream')
  await page.evaluate(() => (window as any).__audit.emit(1, { type: 'done', full_response: 'new answer' }, true))
})

test('late nonstream response and older history cannot replace current state', async ({ page }) => {
  await exposeStore(page)
  await page.evaluate(() => {
    const p = (window as any).__audit
    p.pending = []
    window.fetch = () => new Promise<Response>(resolve => { p.pending.push(resolve) })
    p.send = p.store.sendMessage('old nonstream')
  })
  await page.evaluate(() => {
    const p = (window as any).__audit
    p.store.newSession()
    p.pending[0](Response.json({ response: 'OLD', session_id: 'old', metadata: {} }))
  })
  await page.evaluate(() => (window as any).__audit.send)
  expect(await page.evaluate(() => (window as any).__audit.store.messages.length)).toBe(0)
  await page.evaluate(() => {
    const p = (window as any).__audit
    p.first = p.store.loadHistory('first')
    p.second = p.store.loadHistory('second')
    p.pending[2](Response.json({ messages: [{ role: 'assistant', content: 'new history' }] }))
  })
  await page.evaluate(() => (window as any).__audit.second)
  await page.evaluate(() => {
    const p = (window as any).__audit
    p.pending[1](Response.json({ messages: [{ role: 'assistant', content: 'OLD HISTORY' }] }))
  })
  await page.evaluate(() => (window as any).__audit.first)
  expect(await page.evaluate(() => (window as any).__audit.store.sessionId)).toBe('second')
  await expect(page.getByTestId('message').last()).toContainText('new history')
  await screenshot(page, 'audit-repairs', 'isolated-history')
})

test('admin uses memory-only credentials and preserves mode after rejection', async ({ page }) => {
  let supplied = ''
  await page.route('**/api/admin/degradation/mode/*', async route => {
    supplied = route.request().headers()['x-admin-key'] || ''
    await route.fulfill({ status: supplied === 'test-admin-key' ? 200 : 401,
      json: supplied === 'test-admin-key' ? { status: 'success' } : { detail: 'invalid key' } })
  })
  await page.goto('/admin')
  await page.getByTestId('degradation-mode-offline').click()
  await expect(page.getByTestId('admin-error')).toBeVisible()
  await expect(page.getByTestId('degradation-mode-full')).toHaveClass(/active/)
  await screenshot(page, 'audit-repairs', 'admin-rejection')
  await page.getByTestId('admin-key').fill('test-admin-key')
  await page.getByTestId('degradation-mode-offline').click()
  await expect(page.getByTestId('degradation-mode-offline')).toHaveClass(/active/)
  expect(supplied).toBe('test-admin-key')
  expect(await page.evaluate(() => JSON.stringify({ ...localStorage, ...sessionStorage }))).not.toContain('test-admin-key')
  await screenshot(page, 'audit-repairs', 'admin-authorized')
})

test('session partial listing and delete failure remain visible', async ({ page }) => {
  let unavailable = false
  await page.route('**/api/sessions', async route => {
    await route.fulfill(unavailable ? { status: 503, json: { detail: 'unavailable' } } : {
      json: { sessions: [{ session_id: 'known', title: 'Known session', message_count: null }],
        total: 1, complete: false, degraded: true, backend: 'fallback' },
    })
  })
  await page.route('**/api/sessions/known', route => route.fulfill({ status: 503, json: { detail: 'retry' } }))
  await page.goto('/sessions')
  await expect(page.getByTestId('session-warning')).toBeVisible()
  await expect(page.getByTestId('session-card')).toContainText('暂不可用')
  autoConfirmDialog(page)
  await page.getByTestId('session-delete').click()
  await expect(page.getByTestId('session-error')).toBeVisible()
  await expect(page.getByTestId('session-card')).toHaveCount(1)
  unavailable = true
  await page.getByTestId('session-refresh').click()
  await expect(page.getByTestId('session-error')).toBeVisible()
  await expect(page.getByTestId('session-card')).toHaveCount(1)
  await expect(page.getByTestId('session-empty')).toHaveCount(0)
  await screenshot(page, 'audit-repairs', 'session-partial-error')
})
