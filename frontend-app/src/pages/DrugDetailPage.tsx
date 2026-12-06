// Drug detail page — shown when clicking a drug in the Drugs tab
// No landscape table (single-drug comparison is meaningless).
// Shows: phase breakdown, readout timeline, top sponsors, trial list.
import { useEffect, useState } from 'react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell, ReferenceLine } from 'recharts'
import { fetchSponsors, fetchReadouts } from '../api'
import type { SponsorRow, ReadoutRow } from '../types'
import { TrialsList } from '../components/TrialsList'
import { SponsorChart } from '../components/SponsorChart'

interface Props {
  drug: string
}

const PHASE_ORDER = ['PHASE1','PHASE2','PHASE2_3','PHASE3','PHASE4','OBSERVATIONAL']
const PHASE_LABEL: Record<string, string> = {
  PHASE1: 'Ph 1', PHASE2: 'Ph 2', PHASE2_3: 'Ph 2/3',
  PHASE3: 'Ph 3', PHASE4: 'Ph 4', OBSERVATIONAL: 'Obs.',
}
const PHASE_COLOR: Record<string, string> = {
  PHASE1: '#fca5a5', PHASE2: '#f87171', PHASE2_3: '#ef4444',
  PHASE3: '#dc2626', PHASE4: '#991b1b', OBSERVATIONAL: '#94a3b8',
}

type ViewTab = 'Overview' | 'Trials'

export function DrugDetailPage({ drug }: Props) {
  const [sponsors,  setSponsors]  = useState<SponsorRow[]>([])
  const [readouts,  setReadouts]  = useState<ReadoutRow[]>([])
  const [loading,   setLoading]   = useState(true)
  const [viewTab,   setViewTab]   = useState<ViewTab>('Overview')

  // Phase breakdown via readouts per-phase (computed from trials endpoint gives full picture)
  const [phaseData, setPhaseData] = useState<{ phase: string; count: number }[]>([])
  const [totalTrials, setTotalTrials] = useState(0)

  useEffect(() => {
    setLoading(true)
    setViewTab('Overview')
    Promise.all([
      fetchSponsors({ drug, limit: 10 }),
      fetchReadouts({ drug }),
      // Fetch per-phase counts in parallel
      ...PHASE_ORDER.map(ph =>
        fetch(`/api/trials?drug=${encodeURIComponent(drug)}&phase=${ph}&page_size=1`)
          .then(r => r.json())
          .then(d => ({ phase: ph, count: d.total as number }))
      ),
      fetch(`/api/trials?drug=${encodeURIComponent(drug)}&page_size=1`)
        .then(r => r.json()).then(d => d.total as number),
    ]).then(results => {
      const [sp, ro, ...rest] = results as [SponsorRow[], ReadoutRow[], ...({ phase: string; count: number } | number)[]]
      const total = rest.pop() as number
      const phases = rest as { phase: string; count: number }[]
      setSponsors(sp)
      setReadouts(ro)
      setPhaseData(phases.filter(p => p.count > 0))
      setTotalTrials(total)
      setLoading(false)
    })
  }, [drug])

  const peakReadout = readouts.reduce<ReadoutRow | null>(
    (best, r) => r.count > (best?.count ?? 0) ? r : best, null
  )
  const currentYear = new Date().getFullYear()

  const phaseChart = phaseData
    .sort((a, b) => PHASE_ORDER.indexOf(a.phase) - PHASE_ORDER.indexOf(b.phase))
    .map(p => ({
      label: PHASE_LABEL[p.phase] ?? p.phase,
      count: p.count,
      fill:  PHASE_COLOR[p.phase] ?? '#94a3b8',
    }))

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

            {/* Primary completion timeline */}
            <div className="card">
              <div className="card-title">Primary completions by year</div>
              <div className="card-subtitle">{readouts.length} years with data</div>
              {loading
                ? <div className="skeleton" style={{ height: 170 }} />
                : (
                  <ResponsiveContainer width="100%" height={170}>
                    <BarChart data={readouts} margin={{ top: 8, right: 4, bottom: 0, left: -18 }} barCategoryGap="20%">
                      <XAxis dataKey="year" tick={{ fontSize: 10, fill: 'var(--text-4)' }} axisLine={false} tickLine={false} interval="preserveStartEnd" />
                      <YAxis tick={{ fontSize: 10, fill: 'var(--text-4)' }} axisLine={false} tickLine={false} />
                      <Tooltip
                        contentStyle={{ border: '1px solid var(--border)', borderRadius: 8, fontSize: 12 }}
                        formatter={(v) => [v, 'Trials']}
                        labelFormatter={(l) => `${l}`}
                      />
                      <ReferenceLine x={currentYear} stroke="var(--text-4)" strokeDasharray="3 3" strokeWidth={1} />
                      <Bar dataKey="count" radius={[2, 2, 0, 0]} maxBarSize={28}>
                        {readouts.map(row => (
                          <Cell key={row.year}
                            fill={row.year <= currentYear ? '#c0392b' : '#f4a89a'} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                )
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
