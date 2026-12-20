// The only place that talks to the backend. No API keys ever live in the browser.
const BASE = (import.meta.env.VITE_API_URL ?? '').replace(/\/$/, '')
const OFFLINE = 'Cannot reach the AdShield server. Start the backend on port 8000 and try again.'

async function request(path, options) {
  let response
  try {
    response = await fetch(BASE + path, options)
  } catch {
    throw new Error(OFFLINE)
  }
  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    throw new Error(data?.detail || (response.status >= 500 ? OFFLINE : `Request failed (${response.status}).`))
  }
  if (data === null) throw new Error('The server sent a reply the app could not read.')
  return data
}

export const api = {
  health: () => request('/api/health'),
  auditText: (text, opts = {}) => {
    const o = typeof opts === 'boolean' ? { useAi: opts } : opts
    const { useAi = false, checkLinks = true, inspectLinkContent = false } = o
    return request('/api/audit/text', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, use_ai: useAi, check_links: checkLinks, inspect_link_content: inspectLinkContent }),
    })
  },
  auditImage: (file, { useAi, useVision, checkLinks = true, inspectLinkContent = false }) => {
    const form = new FormData()
    form.append('file', file)
    form.append('use_ai', useAi)
    form.append('use_vision', useVision)
    form.append('check_links', checkLinks)
    form.append('inspect_link_content', inspectLinkContent)
    return request('/api/audit/image', { method: 'POST', body: form })
  },
  checkLink: (url, opts = {}) => {
    const o = typeof opts === 'boolean' ? { inspectContent: opts } : opts
    const { inspectContent = false, useAi = false } = o
    return request('/api/links/check', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url, inspect_content: inspectContent, use_ai: useAi }),
    })
  },
  history: ({ limit = 10, offset = 0, risk } = {}) =>
    request(`/api/audit/history?limit=${limit}&offset=${offset}${risk ? `&risk=${risk}` : ''}`),
  audit: (id) => request(`/api/audit/${encodeURIComponent(id)}`),
  deleteAudit: (id) => request(`/api/audit/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  samples: () => request('/api/samples'),
  stats: () => request('/api/dashboard/stats'),
  assetUrl: (path) => BASE + path,
}
