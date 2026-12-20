import { Gauge, ListChecks, OctagonAlert, ScanSearch, ShieldCheck, TriangleAlert } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { CategoryRisk, RiskDistribution, ScoreTrend } from '../components/charts.jsx'
import HistoryTable from '../components/HistoryTable.jsx'
import { Card, ErrorBanner, Spinner } from '../components/ui.jsx'
import { useApi } from '../hooks/useApi.js'
import { api } from '../services/api.js'
import { RISK } from '../utils/risk.js'

function Stat({ label, value, icon: Icon, color }) {
  return (
    <div className="glass p-4">
      <div className="flex items-center justify-between gap-2 text-sm text-soft">
        {label}
        <Icon className="size-4 shrink-0" style={{ color }} aria-hidden />
      </div>
      <p className="font-display mt-2 text-3xl font-extrabold">{value}</p>
    </div>
  )
}

export default function DashboardPage() {
  const { data: stats, error, loading, reload } = useApi(api.stats)
  const [progress, setProgress] = useState(null)
  const [runError, setRunError] = useState(null)

  const auditAllSamples = async () => {
    setRunError(null)
    try {
      const samples = await api.samples()
      for (const [index, sample] of samples.entries()) {
        setProgress(`Auditing sample ${index + 1} of ${samples.length}`)
        await api.auditText(sample.text, { useAi: false, checkLinks: false, inspectLinkContent: false })
      }
      await reload()
    } catch (problem) {
      setRunError(problem.message)
    } finally {
      setProgress(null)
    }
  }

  if (error) return <ErrorBanner message={error} onRetry={reload} />
  if (!stats) return <Spinner label="Loading dashboard" />

  if (stats.total === 0) {
    return (
      <Card className="py-14 text-center">
        <ScanSearch className="mx-auto size-10 text-muted" aria-hidden />
        <h2 className="mt-4 text-2xl font-bold">No audits yet</h2>
        <p className="mx-auto mt-2 max-w-md text-soft">Audit an ad of your own, or run the six sample ads through the engine to fill this dashboard with real results.</p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <Link to="/app/audit" className="btn btn-primary">
            Audit an ad
          </Link>
          <button type="button" className="btn btn-ghost" onClick={auditAllSamples} disabled={Boolean(progress)}>
            {progress ?? 'Audit all six samples'}
          </button>
        </div>
        {runError && (
          <div className="mt-5 text-left">
            <ErrorBanner message={runError} />
          </div>
        )}
      </Card>
    )
  }

  return (
    <div className="space-y-6" aria-busy={loading}>
      <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-5">
        <Stat label="Ads analysed" value={stats.total} icon={ListChecks} color="#7c83ff" />
        <Stat label="Low risk" value={stats.low} icon={ShieldCheck} color={RISK.low.color} />
        <Stat label="Medium risk" value={stats.medium} icon={TriangleAlert} color={RISK.medium.color} />
        <Stat label="High risk" value={stats.high} icon={OctagonAlert} color={RISK.high.color} />
        <Stat label="Average trust score" value={stats.average_score} icon={Gauge} color="#7c83ff" />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-3 text-lg font-bold">Ads by risk level</h2>
          <RiskDistribution stats={stats} />
        </Card>
        <Card>
          <h2 className="text-lg font-bold">Risk by category</h2>
          <p className="mb-3 text-sm text-muted">Average penalty per ad, 0 to 100</p>
          <CategoryRisk stats={stats} />
        </Card>
      </div>

      <Card>
        <h2 className="mb-3 text-lg font-bold">Trust score of the last {stats.trend.length} audits</h2>
        <ScoreTrend trend={stats.trend} />
      </Card>

      <Card>
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-lg font-bold">Recent audits</h2>
          <Link to="/app/history" className="text-sm font-semibold text-[#b7a6ff] hover:underline">
            View all
          </Link>
        </div>
        <HistoryTable items={stats.recent} />
      </Card>
    </div>
  )
}
