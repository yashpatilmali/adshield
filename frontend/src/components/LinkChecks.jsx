import { ExternalLink, Link2, ShieldAlert } from 'lucide-react'

import { RISK } from '../utils/risk.js'
import { Card } from './ui.jsx'

const VERDICT = {
  suspicious: { label: 'Suspicious signals', color: RISK.high.color },
  unverified: { label: 'Not verified', color: RISK.medium.color },
  no_known_threat: { label: 'No known threat (not verified safe)', color: '#60a5fa' },
  clear: { label: 'No obvious red flags', color: RISK.low.color },
}

export default function LinkChecks({ links = [] }) {
  if (!links.length) return null
  return (
    <Card>
      <h2 className="flex items-center gap-2 text-xl font-bold">
        <Link2 className="size-5" aria-hidden />
        Links found in the ad
      </h2>
      <p className="mt-2 text-sm text-soft">
        Links are checked for visible red flags, safe redirect/destination signals, optional reputation lookup, and optional content cues.
        This does <span className="font-semibold text-text">not</span> prove a site is authentic or safe. Never enter OTP/password/UPI PIN from ad links.
      </p>

      <div className="mt-4 space-y-4">
        {links.map((link) => {
          const v = VERDICT[link.verdict] || VERDICT.unverified
          return (
            <div key={`${link.url}-${link.final_url || ''}`} className="rounded-xl border border-line bg-black/20 p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="flex items-center gap-2 font-semibold break-all">
                    <ExternalLink className="size-4 shrink-0 text-muted" aria-hidden />
                    {link.url}
                  </p>
                  <p className="mt-1 text-sm text-muted">Domain: {link.domain}</p>
                  {link.final_url && link.final_url !== link.normalized_url && (
                    <p className="mt-1 text-sm text-muted break-all">Final URL: {link.final_url}</p>
                  )}
                  {link.http_status != null && <p className="mt-1 text-sm text-muted">HTTP status: {link.http_status}</p>}
                </div>
                <span className="rounded-full border px-2.5 py-1 text-xs font-semibold" style={{ borderColor: `${v.color}66`, color: v.color, background: `${v.color}14` }}>
                  {v.label}
                </span>
              </div>

              <p className="mt-3 text-sm">{link.summary}</p>

              {link.redirect_chain?.length > 1 && (
                <div className="mt-3 text-sm text-muted">
                  <p className="font-medium text-soft">Redirect chain</p>
                  <ul className="mt-1 list-disc pl-5 break-all">
                    {link.redirect_chain.map((u, i) => <li key={`${u}-${i}`}>{u}</li>)}
                  </ul>
                </div>
              )}

              {link.signals?.length > 0 && (
                <ul className="mt-3 space-y-2 text-sm">
                  {link.signals.map((signal, i) => (
                    <li key={`${link.url}-${i}`} className="flex gap-2">
                      <ShieldAlert className="mt-0.5 size-4 shrink-0" style={{ color: v.color }} aria-hidden />
                      <span><span className="font-medium">{signal.label}:</span> {signal.detail} {signal.source ? <span className="text-muted">({signal.source})</span> : null}</span>
                    </li>
                  ))}
                </ul>
              )}

              {link.content_inspection && (link.content_inspection.title || link.content_inspection.notes?.length > 0 || link.content_inspection.buyer_checks?.length > 0) && (
                <div className="mt-3 rounded-lg border border-line/70 bg-black/20 p-3 text-sm">
                  <p className="font-medium">Destination content cues (safe fetch, no JS)</p>
                  {link.content_inspection.title && <p className="mt-1 text-muted">Page title: {link.content_inspection.title}</p>}
                  {link.content_inspection.listing_title && <p className="mt-1 text-muted">Listing: {link.content_inspection.listing_title}</p>}
                  {link.content_inspection.listing_price && <p className="mt-1 text-muted">Price cue: {link.content_inspection.listing_price}</p>}
                  {link.content_inspection.seller_name && <p className="mt-1 text-muted">Seller: {link.content_inspection.seller_name}{link.content_inspection.seller_age ? ` (${link.content_inspection.seller_age})` : ''}</p>}
                  {link.content_inspection.location_claims?.length > 0 && <p className="mt-1 text-muted">Location claims: {link.content_inspection.location_claims.join(', ')}</p>}
                  {link.content_inspection.notes?.length > 0 && (
                    <ul className="mt-2 list-disc pl-5 space-y-1">
                      {link.content_inspection.notes.map((n, i) => <li key={i}>{n}</li>)}
                    </ul>
                  )}
                  {link.content_inspection.buyer_checks?.length > 0 && (
                    <div className="mt-3 border-t border-line/60 pt-2">
                      <p className="font-medium">Before you pay</p>
                      <ul className="mt-1 list-disc pl-5 space-y-1 text-muted">
                        {link.content_inspection.buyer_checks.map((n, i) => <li key={i}>{n}</li>)}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </div>
          )
        })}
      </div>
    </Card>
  )
}
