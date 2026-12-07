// Sponsor detail page — stats, top drugs table, phase bar chart, readout timeline
import { useEffect, useState } from 'react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts'
import type { SponsorDetail } from '../api'
import { fetchSponsorDetail, fetchReadouts } from '../api'
import { ReadoutChart } from '../components/ReadoutChart'
import { TrialsList } from '../components/TrialsList'
import type { ReadoutRow } from '../types'

interface Props {
  name: string
}

const PHASE_COLORS: Record<string, string> = {
  PHASE1:       '#fca5a5',
  PHASE2:       '#f87171',
  PHASE2_3:     '#ef4444',
  PHASE3:       '#dc2626',
  PHASE4:       '#991b1b',
  OBSERVATIONAL:'#cbd5e1',
  'No phase':   '#e2e8f0',
}

export function SponsorsDetailPage({ name }: Props) {
  const [data,     setData]     = useState<SponsorDetail[]>([])
  const [loading,  setLoading]  = useState(true)
  const [selected, setSelected] = useState(0)
  const [readouts, setReadouts] = useState<ReadoutRow[]>([])

  useEffect(() => {
    setLoading(true)
    fetchSponsorDetail(name).then(d => {
      setData(d)
      setLoading(false)
      if (d.length > 0) {
        fetchReadouts({ sponsor: d[0].sponsor }).then(setReadouts)
      }
    })
  }, [name])

  if (loading) {
    return (
      <div style={{ padding: '24px 28px', display: 'flex', flexDirection: 'column', gap: 16 }}>
        {[...Array(3)].map((_, i) => <div key={i} className="skeleton" style={{ height: 120, borderRadius: 10 }} />)}
      </div>
    )
  }

  if (data.length === 0) {
    return (
      <div style={{ padding: '64px 28px', textAlign: 'center', color: 'var(--text-4)' }}>
        <p style={{ fontSize: 15, fontWeight: 600 }}>No sponsors found for "{name}"</p>
      </div>
    )
  }

  const sp = data[selected]

  // Phase chart data — merge NA into 'No phase', ordered sensibly
  const PHASE_ORDER = ['PHASE1', 'PHASE2', 'PHASE2_3', 'PHASE3', 'PHASE4', 'OBSERVATIONAL', 'No phase']
  const mergedPhases = new Map<string, number>()
  for (const p of sp.phase_breakdown) {
    const key = (p.phase === 'NA' || p.phase === '' || p.phase === null) ? 'No phase' : p.phase
    mergedPhases.set(key, (mergedPhases.get(key) ?? 0) + p.count)
  }
  const phaseChart = [...mergedPhases.entries()]
    .sort((a, b) => PHASE_ORDER.indexOf(a[0]) - PHASE_ORDER.indexOf(b[0]))
    .map(([phase, count]) => ({
      phase: phase.replace('PHASE', 'Ph ').replace('_', '/'),
      count,
      fill:  PHASE_COLORS[phase] ?? '#94a3b8',
    }))

  return (
    <div style={{ padding: '24px 28px' }}>

      {/* ── Heading ───────────────────────────────── */}
      <div className="page-heading">
        <h1>{data.length > 1 ? `${data.length} sponsors matching "${name}"` : sp.sponsor}</h1>
        <p style={{ marginTop: 4 }}>
          {sp.target_count} target{sp.target_count !== 1 ? 's' : ''} ·{' '}
          {sp.drug_count} drug{sp.drug_count !== 1 ? 's' : ''} ·{' '}
          {sp.trial_count} trial{sp.trial_count !== 1 ? 's' : ''}
          {(sp.targets ?? []).length > 0 && (
            <span style={{ marginLeft: 10, color: 'var(--accent)', fontWeight: 600 }}>
              {(sp.targets ?? []).slice(0, 5).join(' · ')}{(sp.targets ?? []).length > 5 ? ` +${(sp.targets ?? []).length - 5}` : ''}
            </span>
          )}
        </p>
      </div>

      {/* ── Sponsor selector (if multiple matches) ── */}
      {data.length > 1 && (
        <div style={{ display: 'flex', gap: 8, marginTop: 16, flexWrap: 'wrap' }}>
          {data.map((s, i) => (
            <button key={s.sponsor} onClick={() => setSelected(i)}
              style={{
                padding: '5px 14px',
                borderRadius: 20,
                border: '1px solid var(--border)',
                background: i === selected ? 'var(--text-1)' : 'var(--surface)',
                color: i === selected ? '#fff' : 'var(--text-2)',
                fontSize: 13, cursor: 'pointer', fontFamily: 'inherit',
              }}>
              {s.sponsor} ({s.trial_count})
            </button>
          ))}
        </div>
      )}

      <div style={{ display: 'flex', gap: 20, marginTop: 20, alignItems: 'flex-start' }}>

        {/* ── Left column ───────────────────────────── */}
        <div style={{ flex: '0 0 340px', display: 'flex', flexDirection: 'column', gap: 16 }}>

          {/* Summary stats */}
          <div className="card">
            <div className="card-title" style={{ marginBottom: 14 }}>Overview</div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
              {[
                { label: 'Total trials',  value: sp.trial_count,   color: 'var(--text-1)' },
                { label: 'Phase 3',       value: sp.phase3,         color: 'var(--accent)' },
                { label: 'Recruiting',    value: sp.recruiting,     color: '#16a34a' },
                { label: 'Completed',     value: sp.completed,      color: 'var(--text-3)' },
                { label: 'Drugs',         value: sp.drug_count,     color: 'var(--indigo)' },
                { label: 'Targets',       value: sp.target_count,   color: 'var(--indigo)' },
              ].map(({ label, value, color }) => (
                <div key={label} style={{ padding: '10px 12px', background: 'var(--bg)', borderRadius: 8 }}>
                  <div style={{ fontSize: 20, fontWeight: 700, color }}>{value}</div>
                  <div style={{ fontSize: 11, color: 'var(--text-4)', marginTop: 2 }}>{label}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Phase bar chart */}
          <div className="card">
            <div className="card-title">Trials by phase</div>
            <div className="card-subtitle">{sp.trial_count.toLocaleString()} total</div>
            <ResponsiveContainer width="100%" height={160}>
              <BarChart data={phaseChart} margin={{ top: 4, right: 8, bottom: 0, left: -20 }} barCategoryGap="25%">
                <XAxis dataKey="phase" tick={{ fontSize: 10, fill: 'var(--text-4)' }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 10, fill: 'var(--text-4)' }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ border: '1px solid var(--border)', borderRadius: 8, fontSize: 12 }}
                  formatter={(v) => [`${Number(v ?? 0).toLocaleString()} (${(Number(v ?? 0) / sp.trial_count * 100).toFixed(0)}%)`, 'Trials']}
                />
                <Bar dataKey="count" radius={[3, 3, 0, 0]}>
                  {phaseChart.map(entry => <Cell key={entry.phase} fill={entry.fill} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>

          {/* Completion timeline */}
          {readouts.length > 0 && (
            <div className="card">
              <div className="card-title">Primary completion timeline</div>
              <div className="card-subtitle">{readouts.length} years with data</div>
              <ReadoutChart rows={readouts} />
            </div>
          )}
        </div>

        {/* ── Right column ──────────────────────────── */}
        <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 16 }}>

          {/* Top 5 drugs table */}
          <div className="card">
            <div className="card-title" style={{ marginBottom: 14 }}>Top drugs</div>
            <table className="trials-table">
              <thead>
                <tr>
                  <th>Drug</th>
                  <th>Target</th>
                  <th style={{ textAlign: 'right' }}>Trials</th>
                  <th style={{ textAlign: 'right' }}>Phase 3</th>
                </tr>
              </thead>
              <tbody>
                {sp.top_drugs.map(d => (
                  <tr key={d.name}>
                    <td style={{ fontWeight: 600 }}>{d.name}</td>
                    <td>
                      {(d.targets ?? []).map(t => (
                        <span key={t} style={{
                          display: 'inline-block', padding: '1px 7px', borderRadius: 10,
                          background: 'var(--accent-lt)', color: 'var(--accent)',
                          fontSize: 11, fontWeight: 600, marginRight: 4,
                        }}>{t}</span>
                      ))}
                    </td>
                    <td style={{ textAlign: 'right', fontWeight: 600 }}>{d.trial_count}</td>
                    <td style={{ textAlign: 'right', color: 'var(--accent)', fontWeight: 600 }}>{d.phase3_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Trial list for this sponsor */}
          <div className="card">
            <div className="card-title" style={{ marginBottom: 14 }}>All trials</div>
            <TrialsList sponsorOverride={sp.sponsor} />
          </div>

        </div>
      </div>
    </div>
  )
}
