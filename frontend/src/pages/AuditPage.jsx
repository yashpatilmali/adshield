import { FileText, ImagePlus, ScanSearch, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

import AuditLoader from '../components/AuditLoader.jsx'
import AuditReport from '../components/AuditReport.jsx'
import LinkChecker from '../components/LinkChecker.jsx'
import { Card, ErrorBanner, Toggle } from '../components/ui.jsx' 
import { useApi } from '../hooks/useApi.js'
import { useAudit } from '../hooks/useAudit.js'
import { api } from '../services/api.js'

const MAX_TEXT = 10000
const MAX_FILE_MB = 8
const TYPES = ['image/png', 'image/jpeg', 'image/webp']
const PLACEHOLDER = 'Paste the ad here, for example:\n\n🔥 MEGA SALE! 90% OFF. Was ₹9,999, now only ₹999!\nOnly 2 left. Offer ends in 5 minutes. 100% guaranteed results.'
const EXAMPLES = ['banners/flash-sale.png', 'banners/miracle-cream.png', 'banners/honest-sale.png']

export default function AuditPage() {
  const location = useLocation()
  const navigate = useNavigate()
  const { data: health } = useApi(api.health)
  const aiAvailable = Boolean(health?.ai.available)
  const { status, result, error, step, run, reset } = useAudit()

  const [tab, setTab] = useState('text')
  const [text, setText] = useState('')
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState(null)
  const [fileError, setFileError] = useState(null)
  const [useAi, setUseAi] = useState(false)
  const [useVision, setUseVision] = useState(false)
  const [checkLinks, setCheckLinks] = useState(true)
  const [inspectLinkContent, setInspectLinkContent] = useState(false)
  const [dragging, setDragging] = useState(false)
  const outputRef = useRef(null)
  const inputRef = useRef(null)
  const handled = useRef(null)

  useEffect(() => {
    setUseAi(aiAvailable)
  }, [aiAvailable])

  // Object URLs must be released when the picture changes.
  useEffect(() => {
    if (!file) {
      setPreview(null)
      return undefined
    }
    const url = URL.createObjectURL(file)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [file])

  const showOutput = () => requestAnimationFrame(() => outputRef.current?.scrollIntoView({ block: 'start' }))

  // "New audit", "Audit this ad" and "Audit again" arrive as navigation state.
  useEffect(() => {
    const state = location.state
    if (!state || handled.current === location.key) return
    handled.current = location.key
    setTab('text')
    setFile(null)
    setText(state.text ?? '')
    if (state.autoRun) {
      // Samples use AI too when a key is configured; ask the server, as the toggle may not have loaded yet.
      run(() => api.health().then((server) => api.auditText(state.text, { useAi: server.ai.available, checkLinks: true, inspectLinkContent: false })))
      showOutput()
    } else reset()
    navigate(location.pathname, { replace: true, state: null })
  }, [location, navigate, run, reset])

  const chooseFile = (chosen) => {
    if (!chosen) return
    setFileError(null)
    if (!TYPES.includes(chosen.type)) return setFileError('Unsupported file type. Choose a PNG, JPG, JPEG or WEBP image.')
    if (chosen.size > MAX_FILE_MB * 1024 * 1024) return setFileError(`That image is larger than ${MAX_FILE_MB} MB.`)
    setFile(chosen)
    reset()
  }

  const chooseExample = async (path) => {
    setFileError(null)
    try {
      const response = await fetch(`${import.meta.env.BASE_URL}${path}`)
      if (!response.ok) throw new Error()
      chooseFile(new File([await response.blob()], path.split('/').pop(), { type: 'image/png' }))
    } catch {
      setFileError('Could not load the example banner.')
    }
  }

  const submit = (event) => {
    event.preventDefault()
    const useAiNow = useAi && aiAvailable
    const linkOpts = { checkLinks, inspectLinkContent }
    run(
      tab === 'text'
        ? () => api.auditText(text, { useAi: useAiNow, ...linkOpts })
        : () => api.auditImage(file, { useAi: useAiNow, useVision: useVision && aiAvailable, ...linkOpts }),
    )
    showOutput()
  }

  const editText = (value) => {
    setTab('text')
    setText(value)
    reset()
    window.scrollTo({ top: 0 })
  }

  const busy = status === 'loading'
  const ready = tab === 'text' ? text.trim().length >= 5 : Boolean(file)
  const aiHint = aiAvailable ? 'Gemini looks for claims the rules may miss.' : 'Off: add a Gemini key to backend/.env. The rule engine works without it.'

  return (
    <div className="space-y-6">
      <Card>
        <div role="tablist" aria-label="Input type" className="inline-flex rounded-xl bg-black/30 p-1">
          {[
            { id: 'text', label: 'Paste text', icon: FileText },
            { id: 'image', label: 'Upload image', icon: ImagePlus },
          ].map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={tab === id}
              className={`flex items-center gap-2 rounded-[9px] px-4 py-2 text-sm font-semibold ${tab === id ? 'bg-white/12 text-white' : 'text-muted hover:text-text'}`}
              onClick={() => {
                setTab(id)
                reset()
              }}
            >
              <Icon className="size-4" aria-hidden />
              {label}
            </button>
          ))}
        </div>

        <form onSubmit={submit} className="mt-4">
          {tab === 'text' ? (
            <div>
              <label htmlFor="ad-text" className="sr-only">
                Advertisement text
              </label>
              <textarea
                id="ad-text"
                value={text}
                onChange={(event) => setText(event.target.value)}
                maxLength={MAX_TEXT}
                rows={8}
                placeholder={PLACEHOLDER}
                className="w-full resize-y rounded-xl border border-line bg-black/30 p-4 leading-relaxed placeholder:text-muted/70 focus:border-violet focus:outline-none"
              />
              <p className="text-right text-xs text-muted">
                {text.length.toLocaleString()} / {MAX_TEXT.toLocaleString()}
              </p>
            </div>
          ) : (
            <div>
              <div
                onDragOver={(event) => {
                  event.preventDefault()
                  setDragging(true)
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={(event) => {
                  event.preventDefault()
                  setDragging(false)
                  chooseFile(event.dataTransfer.files[0])
                }}
                className={`rounded-xl border-2 border-dashed p-5 text-center ${dragging ? 'border-violet bg-violet/10' : 'border-line bg-black/20'}`}
              >
                {preview ? (
                  <div className="relative inline-block">
                    <img src={preview} alt="Preview of the chosen advertisement" className="max-h-80 rounded-lg" />
                    <button
                      type="button"
                      onClick={() => {
                        setFile(null)
                        reset()
                      }}
                      className="absolute top-2 right-2 rounded-full bg-black/75 p-1.5"
                      aria-label="Remove image"
                    >
                      <X className="size-4" />
                    </button>
                  </div>
                ) : (
                  <ImagePlus className="mx-auto size-10 text-muted" aria-hidden />
                )}
                <p className="mt-3 text-sm text-soft">{file ? file.name : `Drop an ad banner or screenshot here. PNG, JPG or WEBP, up to ${MAX_FILE_MB} MB.`}</p>
                <button type="button" className="btn btn-ghost mt-3" onClick={() => inputRef.current.click()}>
                  {file ? 'Choose another image' : 'Choose image'}
                </button>
                <input
                  ref={inputRef}
                  type="file"
                  accept=".png,.jpg,.jpeg,.webp"
                  className="hidden"
                  onChange={(event) => {
                    chooseFile(event.target.files[0])
                    event.target.value = ''
                  }}
                />
              </div>
              <p className="mt-3 flex flex-wrap items-center gap-2 text-sm text-muted">
                Or try an example:
                {EXAMPLES.map((path) => (
                  <button key={path} type="button" className="rounded-full border border-line px-3 py-1 text-soft hover:bg-white/10" onClick={() => chooseExample(path)}>
                    {path.split('/').pop().replace('.png', '').replace('-', ' ')}
                  </button>
                ))}
              </p>
              {fileError && (
                <div className="mt-3">
                  <ErrorBanner message={fileError} />
                </div>
              )}
            </div>
          )}

          <div className="mt-4 flex flex-wrap items-center justify-between gap-4">
            <div className="flex flex-col gap-3">
              <Toggle checked={useAi && aiAvailable} onChange={setUseAi} disabled={!aiAvailable} label="Use AI analysis" hint={aiHint} />
              {tab === 'image' && (
                <Toggle
                  checked={useVision && aiAvailable}
                  onChange={setUseVision}
                  disabled={!aiAvailable}
                  label="Also inspect the image with AI vision"
                  hint="Sends the picture to Gemini to look for visual tricks."
                />
              )}
              <Toggle checked={checkLinks} onChange={setCheckLinks} label="Check links in ad" hint="Checks URL red flags and (if enabled on server) reputation/redirect signals. Never proves authenticity." />
              <Toggle checked={inspectLinkContent && checkLinks} onChange={setInspectLinkContent} disabled={!checkLinks} label="Inspect link destination content (safe mode)" hint="Fetches page content safely (no JS) for suspicious login/payment/download cues. Requires server LINK_CONTENT_INSPECTION=on for full effect." />
            </div>
            <button type="submit" className="btn btn-primary w-full !px-7 !py-3 text-base sm:w-auto" disabled={!ready || busy}>
              <ScanSearch className="size-5" aria-hidden />
              Audit Content
            </button>
          </div>
        </form>
      </Card>

      <div ref={outputRef} className="scroll-mt-20">
        {busy && <AuditLoader step={step} />}
        {status === 'error' && <ErrorBanner message={error} />}
        {status === 'done' && (
          <>
            <p role="status" className="mb-3 text-sm text-clear">
              Audit complete and saved to history.
            </p>
            <AuditReport key={result.id} result={result} onEditText={editText} />
          </>
        )}
      </div>

      <LinkChecker />
    </div>
  )
}
