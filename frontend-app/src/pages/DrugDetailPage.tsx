// Drug detail page — shown when clicking a drug in the Drugs tab
// No landscape table (single-drug comparison is meaningless).
// Shows: phase breakdown, readout timeline (stacked by phase), top sponsors, trial list.
import { useEffect, useState } from 'react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts'
import { fetchSponsors, fetchReadouts } from '../api'
import type { SponsorRow, ReadoutRow } from '../types'
import { TrialsList } from '../components/TrialsList'
import { SponsorChart } from '../components/SponsorChart'
import { ReadoutChart } from '../components/ReadoutChart'

interface Props {
  drug: string
}

type ViewTab = 'Overview' | 'Trials'

export function DrugDetailPage({ drug }: Props) {
  const [sponsors,  setSponsors]  = useState<SponsorRow[]>([])
  const [readouts,  setReadouts]  = useState<ReadoutRow[]>([])
  const [loading,   setLoading]   = useState(true)
  const [viewTab,   setViewTab]   = useState<ViewTab>('Overview')

  useEffect(() => {
    setLoading(true)
    setViewTab('Overview')
    Promise.all([
      fetchSponsors({ drug, limit: 10 }),
      fetchReadouts({ drug }),
    ]).then(([sp, ro]) => {
      setSponsors(sp)
      setReadouts(ro)
      setLoading(false)
    })
  }, [drug])

  const peakReadout = readouts.reduce<ReadoutRow | null>(
    (best, r) => r.count > (best?.count ?? 0) ? r : best, null
  )

  // Derive phase counts by summing readouts across all years —
  // readouts already has per-phase counts, no need for 7 separate API calls
  const sum = (key: keyof ReadoutRow) =>
    readouts.reduce((s, r) => s + (r[key] as number), 0)
  const totalTrials = sum('count')
  const phaseChart = [
    { label: 'Ph 1',  count: sum('phase1'), fill: '#fecaca' },
    { label: 'Ph 2',  count: sum('phase2'), fill: '#f87171' },
    { label: 'Ph 3',  count: sum('phase3'), fill: '#dc2626' },
    { label: 'Ph 4',  count: sum('phase4'), fill: '#991b1b' },
    { label: 'Obs.',  count: sum('observational'), fill: '#94a3b8' },
  ].filter(d => d.count > 0)

  return (
    <div>
      {/* ── Page heading ─────────────────────────── */}
      <div className="page-heading">
        {loading
          ? <div className="skeleton" style={{ height: 28, width: 280 }} />
          : <>
              <h1>{totalTrials.toLocaleString()} trials — {drug}</h1>
              {peakReadout && (
                <p>Completions peak in {peakReadout.year} ({peakReadout.count} trials).</p>
              )}
            </>
        }
      </div>

      {/* ── View tabs ────────────────────────────── */}
      <div className="view-tabs">
        {(['Overview', 'Trials'] as ViewTab[]).map(v => (
          <button key={v} className={`view-tab ${viewTab === v ? 'active' : ''}`}
            onClick={() => setViewTab(v)}>{v}</button>
        ))}
      </div>

      {/* ── Overview ─────────────────────────────── */}
      {viewTab === 'Overview' && (
        <div className="main">
          <div className="left-col">

            {/* Phase breakdown bar chart */}
            <div className="card">
              <div className="card-title">Trials by phase</div>
              <div className="card-subtitle">{totalTrials.toLocaleString()} total</div>
              {loading
                ? <div className="skeleton" style={{ height: 180 }} />
                : (
                  <ResponsiveContainer width="100%" height={180}>
                    <BarChart data={phaseChart} margin={{ top: 8, right: 8, bottom: 0, left: -20 }} barCategoryGap="25%">
                      <XAxis dataKey="label" tick={{ fontSize: 11, fill: 'var(--text-4)' }} axisLine={false} tickLine={false} />
                      <YAxis tick={{ fontSize: 11, fill: 'var(--text-4)' }} axisLine={false} tickLine={false} />
                      <Tooltip
                        contentStyle={{ border: '1px solid var(--border)', borderRadius: 8, fontSize: 12 }}
                        formatter={(v) => [v, 'Trials']}
                      />
                      <Bar dataKey="count" radius={[3, 3, 0, 0]} maxBarSize={40}>
                        {phaseChart.map(entry => <Cell key={entry.label} fill={entry.fill} />)}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                )
              }
            </div>

            {/* Primary completion timeline — stacked by phase */}
            <div className="card">
              <div className="card-title">Primary completions by year</div>
              <div className="card-subtitle">{readouts.length} years with data · stacked by phase</div>
              {loading
                ? <div className="skeleton" style={{ height: 170 }} />
                : <ReadoutChart rows={readouts} />
              }
            </div>
          </div>

          {/* Sponsors */}
          <div className="right-col">
            <div className="card">
              <div className="card-title">Who's running trials</div>
              <div className="card-subtitle">Top sponsors by trial count</div>
              {loading
                ? <div className="skeleton" style={{ height: 200 }} />
                : <SponsorChart data={sponsors} />
              }
            </div>
          </div>
        </div>
      )}

      {/* ── Trials list ──────────────────────────── */}
      {viewTab === 'Trials' && (
        <div style={{ padding: '24px 28px' }}>
          <div className="card">
            <TrialsList drug={drug} />
          </div>
        </div>
      )}
    </div>
  )
}
