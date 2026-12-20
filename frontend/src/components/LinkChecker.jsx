import { useState } from 'react'

import { api } from '../services/api.js'
import LinkChecks from './LinkChecks.jsx'
import { Card, ErrorBanner } from './ui.jsx'

export default function LinkChecker() {
  const [url, setUrl] = useState('')
  const [inspectContent, setInspectContent] = useState(false)
  const [useAi, setUseAi] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)

  const submit = async (e) => {
    e.preventDefault()
    if (!url.trim()) return
    setLoading(true); setError(null)
    try {
      const data = await api.checkLink(url.trim(), { inspectContent, useAi })
      setResult([data])
    } catch (err) {
      setError(err.message || 'Link check failed.')
      setResult(null)
    } finally {
      setLoading(false)
    }
  }

  return (
    <Card>
      <h2 className="text-xl font-bold">Check a suspicious link</h2>
      <p className="mt-1 text-sm text-soft">Paste a URL to check red flags, redirects, reputation (if configured), and optional safe content cues. This does not prove authenticity.</p>
      <form onSubmit={submit} className="mt-4 flex flex-col gap-3 sm:flex-row">
        <input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://example.com/login" className="min-w-0 flex-1 rounded-xl border border-line bg-black/30 px-4 py-2.5 focus:border-violet focus:outline-none" />
        <button type="submit" className="btn btn-primary" disabled={loading || !url.trim()}>{loading ? 'Checking...' : 'Check link'}</button>
      </form>
      <div className="mt-3 space-y-2 text-sm text-soft">
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={inspectContent} onChange={(e) => setInspectContent(e.target.checked)} />
          Inspect destination content (safe mode; requires server flag)
        </label>
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={useAi} onChange={(e) => setUseAi(e.target.checked)} />
          Use Gemini URL context (sends URL/evidence to Gemini for page-content analysis; not proof of safety)
        </label>
      </div>
      {error && <div className="mt-3"><ErrorBanner message={error} /></div>}
      {result && <div className="mt-4"><LinkChecks links={result} /></div>}
    </Card>
  )
}
