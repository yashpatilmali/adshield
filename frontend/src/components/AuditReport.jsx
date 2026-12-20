import { motion } from 'framer-motion'
import { Eye, Info, Pencil, TriangleAlert } from 'lucide-react'
import { useRef, useState } from 'react'

import { SEVERITY } from '../utils/risk.js'
import Advisory from './Advisory.jsx'
import DimensionBreakdown from './DimensionBreakdown.jsx'
import FindingDetail from './FindingDetail.jsx'
import HighlightedText, { CLEAR_SENTENCE, Legend } from './HighlightedText.jsx'
import ImageEvidence from './ImageEvidence.jsx'
import LinkChecks from './LinkChecks.jsx'
import RealityTimeline from './RealityTimeline.jsx'
import ScoreRing from './ScoreRing.jsx'
import { Card, RiskBadge } from './ui.jsx' 

const RANK = { high: 3, medium: 2, verify: 1 }

/** The complete audit dashboard for one result. */
export default function AuditReport({ result, onEditText }) {
  const { score, findings, signals, advisory, ai, ocr } = result
  const worst = [...findings].sort((a, b) => RANK[b.severity] - RANK[a.severity] || b.points - a.points)[0]
  const [selected, setSelected] = useState(worst?.id ?? signals[0]?.id ?? CLEAR_SENTENCE)
  const detailRef = useRef(null)

  const finding = findings.find((item) => item.id === selected)
  const signal = signals.find((item) => item.id === selected)
  const adLevel = findings.filter((item) => item.start === null)

  const showFromElsewhere = (id) => {
    setSelected(id)
    // Wait for the panel to re-render, then scroll only if it is out of view.
    requestAnimationFrame(() => detailRef.current?.scrollIntoView({ block: 'nearest' }))
  }

  const textPanel = (
    <div className="min-w-0 rounded-xl bg-black/25 p-4 sm:p-5">
      {ocr && <h3 className="mb-2 text-sm font-semibold text-muted">Extracted text</h3>}
      <HighlightedText segments={result.segments} selected={selected} onSelect={setSelected} />
      {adLevel.length > 0 && (
        <div className="mt-5 border-t border-line pt-4">
          <h3 className="text-sm font-semibold text-muted">Seen across the whole ad</h3>
          <ul className="mt-2 flex flex-col items-start gap-2">
            {adLevel.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  aria-pressed={selected === item.id}
                  className={`mark mark-${item.severity} text-left text-sm ${selected === item.id ? 'mark-selected' : ''}`}
                  onClick={() => setSelected(item.id)}
                >
                  {item.title}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
  const detailPanel = (
    <div
      ref={detailRef}
      className="scroll-mt-20 rounded-xl border border-line p-4 sm:p-5"
      style={{ borderTopColor: SEVERITY[finding?.severity ?? 'clear'].color, borderTopWidth: 3 }}
    >
      <FindingDetail finding={finding} signal={signal} />
    </div>
  )

  return (
    <motion.div className="space-y-6" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      {result.notice && (
        <div role="alert" className="flex gap-3 rounded-xl border border-medium/50 bg-medium/12 px-4 py-3">
          <TriangleAlert className="mt-0.5 size-5 shrink-0 text-medium" aria-hidden />
          <p>{result.notice}</p>
        </div>
      )}

      <Card className="flex flex-col items-center gap-6 sm:flex-row sm:items-center">
        <ScoreRing score={score.trust_score} level={score.risk_level} />
        <div className="min-w-0 text-center sm:text-left">
          <RiskBadge level={score.risk_level} />
          <h2 className="mt-2 text-2xl font-bold sm:text-3xl">{advisory.final_recommendation.action}</h2>
          <p className="mt-2 max-w-2xl text-soft">{advisory.overall_assessment}</p>
          <p className="mt-2 text-sm text-muted">
            Compliance Trust Score. {findings.length} {findings.length === 1 ? 'point' : 'points'} to check.
          </p>
        </div>
      </Card>

      {(ai.message || ai.used) && (
        <div className="flex gap-3 rounded-xl border border-violet/40 bg-violet/10 px-4 py-3 text-sm">
          <Info className="mt-0.5 size-4 shrink-0 text-[#c5b6ff]" aria-hidden />
          <p>
            {ai.message ??
              `AI analysis by ${ai.model} added ${ai.added} and expanded ${ai.enriched} finding(s)` +
                (ai.discarded ? `; ${ai.discarded} quote(s) not found in the ad were discarded` : '') +
                `. ${ai.summary}`}
          </p>
        </div>
      )}

      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-xl font-bold">Evidence in the {ocr ? 'image' : 'text'}</h2>
          {onEditText && (
            <button type="button" className="btn btn-ghost !py-1.5 text-sm" onClick={() => onEditText(result.text)}>
              <Pencil className="size-4" aria-hidden />
              Edit text and audit again
            </button>
          )}
        </div>
        <p className="mt-1 text-sm text-soft">Select a highlighted phrase to see why it was marked.</p>
        <div className="mt-3">
          <Legend />
        </div>

        {result.image_url && ocr ? (
          // Image audits: the picture sits alongside the text read from it.
          <div className="mt-5 grid items-start gap-5 lg:grid-cols-2">
            <ImageEvidence imageUrl={result.image_url} ocr={ocr} selected={selected} onSelect={showFromElsewhere} />
            <div className="min-w-0 space-y-5">
              {textPanel}
              {detailPanel}
            </div>
          </div>
        ) : (
          <div className="mt-5 grid gap-5 lg:grid-cols-[1.25fr_1fr]">
            {textPanel}
            {detailPanel}
          </div>
        )}
      </Card>

      {result.visual_observations.length > 0 && (
        <Card>
          <h2 className="flex items-center gap-2 text-xl font-bold">
            <Eye className="size-5" aria-hidden />
            What the AI saw in the picture
          </h2>
          <ul className="mt-3 list-disc space-y-1.5 pl-5">
            {result.visual_observations.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </Card>
      )}

      <RealityTimeline timeline={result.timeline} onSelect={showFromElsewhere} />
      <LinkChecks links={result.link_checks} />
      <Advisory advisory={advisory} level={score.risk_level} />
      <DimensionBreakdown score={score} />
    </motion.div>
  )
}
