/** Versioned citations survive history and download only through authenticated API requests. */
import { test, expect } from '@playwright/test'
import { screenshot, autoConfirmDialog } from './helpers'

const source = {
  content: '可核对的证据摘录。'.repeat(90) + '摘录结尾可见',
  source: 'manual.txt', title: '运行限制', score: null,
  document_id: 'citation-doc', ingestion_generation: 'generation-one',
  file_hash: 'a'.repeat(64), chunk_id: 'pressure-chunk', page: 7,
  section: '运行限制', original_available: true,
}

test('history citation expands and authenticated original download preserves version', async ({ page }) => {
  await page.route(/\/api\/sessions(?:\?.*)?$/, route => route.fulfill({ json: {
    sessions: [{ session_id: 'citation-history', message_count: 2, title: '引用回归' }], total: 1,
  } }))
  await page.route('**/api/chat/history/citation-history*', route => route.fulfill({ json: {
    session_id: 'citation-history', complete: true, degraded: false, backend: 'fixture',
    messages: [{ role: 'user', content: '运行限制是什么？' }, { role: 'assistant', content: '请依据原件核对运行限制。', sources: [source] }],
  } }))
  const requests: Array<{ url: string; key?: string }> = []
  let versionConflict = false
  await page.route('**/api/documents/citation-doc/original?**', route => {
    const request = route.request()
    const key = request.headers()['x-admin-key']
    requests.push({ url: request.url(), key })
    if (!key) return route.fulfill({ status: 401, json: { detail: 'authentication required' } })
    if (versionConflict) return route.fulfill({ status: 409, json: { detail: 'version conflict' } })
    return route.fulfill({ status: 200, contentType: 'application/octet-stream', body: 'original bytes' })
  })
  await page.goto('/sessions')
  await page.locator('[data-session-id="citation-history"]').click()
  await expect(page.getByTestId('sources-toggle')).toBeVisible()
  await page.getByTestId('sources-toggle').click()
  await expect(page.getByTestId('source-location')).toContainText('第 7 页')
  await expect(page.getByTestId('source-location')).toContainText('运行限制')
  await screenshot(page, 'citations', 'history-source')
  await page.getByTestId('source-expand').click()
  await expect(page.getByTestId('source-excerpt')).toContainText('摘录结尾可见')
  await screenshot(page, 'citations', 'expanded-excerpt')
  await page.getByTestId('source-download').click()
  await expect(page.getByTestId('source-download-error')).toContainText('管理员密钥')
  await screenshot(page, 'citations', 'download-auth-required')
  await page.getByTestId('source-admin-key').fill('test-download-key')
  const download = page.waitForEvent('download')
  await page.getByTestId('source-download').click()
  expect((await download).suggestedFilename()).toBe('manual.txt')
  expect(requests.at(-1)?.key).toBe('test-download-key')
  expect(new URL(requests.at(-1)!.url).searchParams.get('file_hash')).toBe(source.file_hash)
  expect(requests.every(request => !request.url.includes('test-download-key'))).toBeTruthy()
  expect(await page.evaluate(() => JSON.stringify(localStorage))).not.toContain('test-download-key')
  versionConflict = true
  await page.getByTestId('source-download').click()
  await expect(page.getByTestId('source-download-error')).toContainText('版本')
  await screenshot(page, 'citations', 'version-conflict')
})

test('protected document deletion asks for credentials after an unauthorized response', async ({ page }) => {
  let deleted = false
  await page.route(/\/api\/documents(?:\?.*)?$/, route => route.fulfill({ json: { documents: deleted ? [] : [{ id: 'delete-doc', filename: 'manual.txt', status: 'indexed', chunks: 1, size_bytes: 10, created_at: 1 }], total: deleted ? 0 : 1 } }))
  await page.route('**/api/documents/delete-doc', route => {
    if (route.request().headers()['x-admin-key'] !== 'test-delete-key') return route.fulfill({ status: 403 })
    deleted = true
    return route.fulfill({ json: { status: 'success' } })
  })
  autoConfirmDialog(page)
  await page.goto('/documents')
  await page.getByTestId('doc-delete').click()
  await expect(page.getByTestId('document-admin-key')).toBeVisible()
  await screenshot(page, 'citations', 'delete-auth-required')
  await page.getByTestId('document-admin-key').fill('test-delete-key')
  await page.getByTestId('doc-delete').click()
  await expect(page.getByTestId('doc-card')).toHaveCount(0)
  await screenshot(page, 'citations', 'deleted')
})
