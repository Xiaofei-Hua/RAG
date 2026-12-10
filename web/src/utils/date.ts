/** Format a document or session timestamp for its list card. */
export function formatDate(value: number | string, epochSeconds = typeof value === 'number'): string {
  if (!value) return ''
  const date = epochSeconds ? new Date(Number(value) * 1000) : new Date(value)
  return date.toLocaleDateString('zh-CN', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}
