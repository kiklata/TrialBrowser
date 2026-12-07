// CGT (Cell & Gene Therapy) tab — two-level landing: category → cell_type → modality
import { useEffect, useState } from 'react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell, ReferenceLine, PieChart, Pie, Legend as PieLegend } from 'recharts'
import { fetchCgtStats, fetchCgtTargets, fetchCgtTrials, fetchCgtConditions, fetchCgtSponsors, fetchCgtStatus, fetchReadouts, fetchRegions } from '../api'
import type { CgtStat, CgtTargetRow, CgtTrial, ReadoutRow, RegionRow } from '../types'

// Modality icons
const MODALITY_ICON: Record<string, string> = {
  'CAR-T': '🧬', 'TCR-T': '🔬', 'TIL': '🩸', 'γδ T': '⚗️',
  'CAR-NK': '⚡', 'NK': '🛡️',
  'HSC': '🌱', 'MSC': '🔵', 'iPSC': '🔄',
  'DC Vaccine': '💉', 'CAR-Mac': '🦠',
  'Treg': '⚖️', 'Islet': '🍬', 'CIK': '🔺',
  'Gene Addition': '➕', 'Gene Integration': '🔗',
  'DSB Editing': '✂️', 'Base Editing': '🔤',
  'Prime Editing': '✏️', 'Epigenetic Editing': '🧫',
  'siRNA': '📡', 'ASO': '📋', 'mRNA': '💊',
  'Oncolytic Virus': '🦠',
}

// Cell type display order within Cell Therapy
const CELL_TYPE_ORDER = ['T Cell', 'NK Cell', 'Stem Cell', 'Myeloid / DC', 'Treg', 'Islet / Beta Cell', 'CIK']

// Top-level categories and their order
const CATEGORIES = ['Cell Therapy', 'Gene Therapy', 'RNA Therapy', 'Oncolytic Virus']

function PhaseBadge({ phase }: { phase: string | null }) {
  if (!phase) return null
  const label = phase.replace('PHASE', 'Ph ').replace('_', '/')
  return <span className="badge badge-phase">{label}</span>
}

function StatusBadge({ status }: { status: string | null }) {
  if (!status) return null
  const map: Record<string, string> = {
    RECRUITING: 'badge-recruiting', COMPLETED: 'badge-completed',
    NOT_YET_RECRUITING: 'badge-not_yet', ACTIVE_NOT_RECRUITING: 'badge-active',
    TERMINATED: 'badge-terminated',
  }
  const cls = map[status] ?? 'badge-default'
  const label = status.replace(/_/g, ' ').toLowerCase().replace(/\b\w/g, c => c.toUpperCase())
  return <span className={`badge ${cls}`}>{label}</span>
}

type SortKey = 'nct_id' | 'completion' | 'enrollment' | 'status' | 'phase'

function CgtTrialList({ modality, target }: { modality?: string; target?: string }) {
  const [data, setData] = useState<{ total: number; page: number; page_size: number; items: CgtTrial[] } | null>(null)
  const [loading, setLoading] = useState(false)
  const [phase, setPhase] = useState('')
  const [status, setStatus] = useState('')
  const [sponsor, setSponsor] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [sort, setSort] = useState<SortKey>('completion')
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc')

  const load = async (p = 1) => {
    setLoading(true)
    const res = await fetchCgtTrials({
      modality, target,
      phase: phase || undefined, status: status || undefined,
      sponsor: sponsor || undefined, search: search || undefined,
      page: p, page_size: 20, sort, sort_dir: sortDir,
    })
    setData(res); setPage(p); setLoading(false)
  }

  useEffect(() => { load(1) }, [modality, target, sort, sortDir]) // eslint-disable-line

  const toggleSort = (k: SortKey) => {
    if (sort === k) setSortDir(d => d === 'desc' ? 'asc' : 'desc')
    else { setSort(k); setSortDir('desc') }
    setTimeout(() => load(1), 0)
  }

  const SortIcon = ({ k }: { k: SortKey }) => (
    <span style={{ fontSize: 9, marginLeft: 3, color: sort === k ? 'var(--accent)' : 'var(--text-4)' }}>
      {sort === k ? (sortDir === 'desc' ? '▼' : '▲') : '⇅'}
    </span>
  )

  const totalPages = data ? Math.ceil(data.total / data.page_size) : 0

  return (
    <div>
      <div className="filter-bar">
        <select value={phase} onChange={e => setPhase(e.target.value)}>
          {['', '1', '2', '3', '4'].map(p => <option key={p} value={p}>{p ? `Phase ${p}` : 'All phases'}</option>)}
        </select>
        <select value={status} onChange={e => setStatus(e.target.value)}>
          {['', 'RECRUITING', 'COMPLETED', 'NOT_YET_RECRUITING', 'ACTIVE_NOT_RECRUITING', 'TERMINATED']
            .map(s => <option key={s} value={s}>{s || 'All statuses'}</option>)}
        </select>
        <input placeholder="Sponsor…" value={sponsor} onChange={e => setSponsor(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && load(1)} style={{ width: 150 }} />
        <input placeholder="Search title / NCT…" value={search} onChange={e => setSearch(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && load(1)} style={{ width: 200 }} />
        <button className="btn-filter" onClick={() => load(1)}>Search</button>
      </div>

      {loading && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {[...Array(5)].map((_, i) => <div key={i} className="skeleton" style={{ height: 48, borderRadius: 6 }} />)}
        </div>
      )}

      {data && !loading && (
        <>
          <p className="trials-count">{data.total.toLocaleString()} trials</p>
          <table className="trials-table">
            <thead>
              <tr>
                <th className="sortable" onClick={() => toggleSort('nct_id')}>Trial <SortIcon k="nct_id" /></th>
                <th className="sortable" onClick={() => toggleSort('phase')}>Phase <SortIcon k="phase" /></th>
                <th className="sortable" onClick={() => toggleSort('status')}>Status <SortIcon k="status" /></th>
                <th>Sponsor</th>
                <th className="sortable" onClick={() => toggleSort('completion')}>Completion <SortIcon k="completion" /></th>
                <th style={{ textAlign: 'right' }} className="sortable" onClick={() => toggleSort('enrollment')}>N <SortIcon k="enrollment" /></th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((t: CgtTrial) => (
                <tr key={t.nct_id}>
                  <td style={{ maxWidth: 380 }}>
                    <a className="nct-id" href={`https://clinicaltrials.gov/study/${t.nct_id}`} target="_blank" rel="noreferrer">{t.nct_id}</a>
                    <div className="trial-title">{t.title}</div>
                    {t.drugs.length > 0 && (
                      <div className="trial-drugs">{t.drugs.slice(0, 4).join(' · ')}{t.drugs.length > 4 ? ' …' : ''}</div>
                    )}
                  </td>
                  <td><PhaseBadge phase={t.phase} /></td>
                  <td><StatusBadge status={t.status} /></td>
                  <td style={{ fontSize: 12, maxWidth: 180, color: 'var(--text-2)' }}>{t.lead_sponsor}</td>
                  <td style={{ fontSize: 12, whiteSpace: 'nowrap' }}>{t.primary_completion_date?.slice(0, 7) ?? '—'}</td>
                  <td style={{ textAlign: 'right', fontSize: 12 }}>{t.enrollment?.toLocaleString() ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="pagination">
            <button disabled={page <= 1} onClick={() => load(page - 1)}>← Prev</button>
            <span>Page {page} of {totalPages}</span>
            <button disabled={page >= totalPages} onClick={() => load(page + 1)}>Next →</button>
          </div>
        </>
      )}
    </div>
  )
}

/* ── Chart components ── */
const TIMELINE_SEGMENTS = [
  { key: 'phase1', label: 'Ph 1', fill: '#fecaca' },
  { key: 'phase2', label: 'Ph 2', fill: '#f87171' },
  { key: 'phase3', label: 'Ph 3', fill: '#dc2626' },
  { key: 'phase4', label: 'Ph 4', fill: '#991b1b' },
  { key: 'no_phase', label: 'No ph', fill: '#e2e8f0' },
  { key: 'observational', label: 'Obs.', fill: '#94a3b8' },
] as const

function PhaseTimelineChart({ rows }: { rows: ReadoutRow[] }) {
  const currentYear = new Date().getFullYear()
  return (
    <ResponsiveContainer width="100%" height={170}>
      <BarChart data={rows} margin={{ top: 4, right: 4, bottom: 0, left: -18 }} barCategoryGap="20%">
        <XAxis dataKey="year" tick={{ fontSize: 10, fill: 'var(--text-4)' }} axisLine={false} tickLine={false} interval="preserveStartEnd" />
        <YAxis tick={{ fontSize: 10, fill: 'var(--text-4)' }} axisLine={false} tickLine={false} width={28} />
        <Tooltip cursor={{ fill: 'var(--border-2)' }}
          contentStyle={{ border: '1px solid var(--border)', borderRadius: 8, fontSize: 12 }} />
        <Legend wrapperStyle={{ fontSize: 10 }} iconSize={8} verticalAlign="top" align="right" />
        <ReferenceLine x={currentYear} stroke="var(--text-4)" strokeDasharray="3 3" strokeWidth={1} />
        {TIMELINE_SEGMENTS.map(seg => (
          <Bar key={seg.key} dataKey={seg.key} name={seg.label} stackId="phase" fill={seg.fill} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  )
}

function PhaseBarChart({ stat }: { stat: CgtStat }) {
  const data = [
    { phase: 'Ph 1', count: stat.phase1_count, fill: '#fecaca' },
    { phase: 'Ph 2', count: stat.phase2_count, fill: '#f87171' },
    { phase: 'Ph 3', count: stat.phase3_count, fill: '#dc2626' },
  ].filter(d => d.count > 0)
  return (
    <>
      <ResponsiveContainer width="100%" height={170}>
        <BarChart data={data} margin={{ top: 4, right: 8, bottom: 0, left: -20 }} barCategoryGap="30%">
          <XAxis dataKey="phase" tick={{ fontSize: 10, fill: 'var(--text-4)' }} axisLine={false} tickLine={false} />
          <YAxis tick={{ fontSize: 10, fill: 'var(--text-4)' }} axisLine={false} tickLine={false} />
          <Tooltip cursor={{ fill: 'var(--border-2)' }}
            contentStyle={{ border: '1px solid var(--border)', borderRadius: 8, fontSize: 12 }} />
          <Bar dataKey="count" radius={[3, 3, 0, 0]}>
            {data.map(d => <Cell key={d.phase} fill={d.fill} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
      <p style={{ fontSize: 11, color: 'var(--text-4)', marginTop: 4 }}>
        Ph 1 includes Early Phase 1 · Ph 3 includes Ph 2/3
      </p>
    </>
  )
}

function ConditionsChart({ rows }: { rows: { condition: string; trial_count: number }[] }) {
  const max = Math.max(...rows.map(r => r.trial_count), 1)
  const short = (s: string) => s.length > 38 ? s.slice(0, 36) + '…' : s
  return (
    <div>
      {rows.map(r => (
        <div key={r.condition} className="sponsor-row">
          <div className="sponsor-name" title={r.condition} style={{ flex: '0 0 210px' }}>{short(r.condition)}</div>
          <div className="sponsor-bar-track">
            <div className="sponsor-bar-fill" style={{ width: `${(r.trial_count / max) * 100}%` }} />
          </div>
          <div className="sponsor-count">{r.trial_count}</div>
        </div>
      ))}
    </div>
  )
}

function RegionsBarChart({ rows }: { rows: RegionRow[] }) {
  const max = Math.max(...rows.map(r => r.count), 1)
  return (
    <div>
      {rows.map(r => (
        <div key={r.country} className="sponsor-row">
          <div className="sponsor-name" title={r.country} style={{ flex: '0 0 120px' }}>{r.country}</div>
          <div className="sponsor-bar-track">
            <div className="sponsor-bar-fill" style={{ width: `${(r.count / max) * 100}%` }} />
          </div>
          <div className="sponsor-count">{r.count}</div>
        </div>
      ))}
    </div>
  )
}

const STATUS_COLORS: Record<string, string> = {
  RECRUITING:            '#16a34a',
  COMPLETED:             '#6b7280',
  ACTIVE_NOT_RECRUITING: '#3b82f6',
  NOT_YET_RECRUITING:    '#f59e0b',
  TERMINATED:            '#dc2626',
  WITHDRAWN:             '#e879f9',
  SUSPENDED:             '#f97316',
  UNKNOWN:               '#d1d5db',
}
const STATUS_LABEL: Record<string, string> = {
  RECRUITING:            'Recruiting',
  COMPLETED:             'Completed',
  ACTIVE_NOT_RECRUITING: 'Active',
  NOT_YET_RECRUITING:    'Not yet',
  TERMINATED:            'Terminated',
  WITHDRAWN:             'Withdrawn',
  SUSPENDED:             'Suspended',
  UNKNOWN:               'Unknown',
}

function StatusDonut({ rows }: { rows: { status: string; trial_count: number }[] }) {
  if (!rows.length) return null
  const data = rows.map(r => ({
    name: STATUS_LABEL[r.status] ?? r.status,
    value: r.trial_count,
    fill: STATUS_COLORS[r.status] ?? '#d1d5db',
  }))
  return (
    <ResponsiveContainer width="100%" height={170}>
      <PieChart>
        <Pie
          data={data}
          cx="50%"
          cy="50%"
          innerRadius={40}
          outerRadius={62}
          paddingAngle={2}
          dataKey="value"
        >
          {data.map((d, i) => <Cell key={i} fill={d.fill} />)}
        </Pie>
        <Tooltip
          contentStyle={{ border: '1px solid var(--border)', borderRadius: 8, fontSize: 11 }}
          formatter={(v: number) => [v.toLocaleString(), '']}
        />
        <PieLegend
          iconType="circle"
          iconSize={7}
          wrapperStyle={{ fontSize: 10 }}
        />
      </PieChart>
    </ResponsiveContainer>
  )
}

/* ── Detail view ── */
function CgtDetail({ stat, onBack }: { stat: CgtStat; onBack: () => void }) {
  const [targets, setTargets] = useState<CgtTargetRow[]>([])
  const [selectedTarget, setSelectedTarget] = useState<string | null>(null)
  const [conditions, setConditions] = useState<{ condition: string; trial_count: number }[]>([])
  const [sponsors, setSponsors] = useState<{ sponsor: string; trial_count: number }[]>([])
  const [readouts, setReadouts] = useState<ReadoutRow[]>([])
  const [regions, setRegions] = useState<RegionRow[]>([])
  const [statusData, setStatusData] = useState<{ status: string; trial_count: number }[]>([])
  const [chartsLoading, setChartsLoading] = useState(true)

  useEffect(() => {
    fetchCgtTargets(stat.modality).then(setTargets)
    setChartsLoading(true)
    Promise.all([
      fetchCgtConditions(stat.modality, 15),
      fetchCgtSponsors(stat.modality, 10),
      fetchReadouts({ cgt_modality: stat.modality }),
      fetchRegions({ cgt_modality: stat.modality, limit: 10 }),
      fetchCgtStatus(stat.modality),
    ]).then(([c, s, r, rg, st]) => {
      setConditions(c); setSponsors(s); setReadouts(r); setRegions(rg); setStatusData(st)
      setChartsLoading(false)
    })
  }, [stat.modality])

  return (
    <div style={{ padding: '24px 28px' }}>
      <button onClick={onBack} style={{
        background: 'none', border: '1px solid var(--border)', borderRadius: 6,
        padding: '5px 12px', cursor: 'pointer', fontSize: 13, color: 'var(--text-2)',
        fontFamily: 'inherit', marginBottom: 16,
      }}>← Back</button>

      <div className="page-heading" style={{ padding: 0, marginBottom: 20 }}>
        <h1>{MODALITY_ICON[stat.modality] ?? '🧬'} {stat.modality}</h1>
        <p>
          {stat.category}{stat.cell_type ? ` · ${stat.cell_type}` : ''} ·{' '}
          {stat.trial_count.toLocaleString()} trials · {stat.phase3_count} Phase 3 · {stat.recruiting_count} Recruiting
        </p>
      </div>

      <div style={{ display: 'flex', gap: 24, alignItems: 'flex-start' }}>
        {targets.length > 0 && (
          <div style={{ flex: '0 0 220px' }}>
            <div className="card">
              <div className="card-title">Target antigens</div>
              <div className="card-subtitle">Click to filter trials</div>
              {targets.map(t => (
                <div key={t.target_antigen}
                  onClick={() => setSelectedTarget(selectedTarget === t.target_antigen ? null : t.target_antigen)}
                  style={{
                    display: 'flex', justifyContent: 'space-between', alignItems: 'center',
                    padding: '7px 10px', borderRadius: 6, cursor: 'pointer', marginBottom: 2,
                    background: selectedTarget === t.target_antigen ? 'var(--accent-lt)' : 'transparent',
                  }}>
                  <span style={{ fontWeight: 600, fontSize: 13,
                    color: selectedTarget === t.target_antigen ? 'var(--accent)' : 'var(--text-1)' }}>
                    {t.target_antigen}
                  </span>
                  <div style={{ display: 'flex', gap: 8, fontSize: 12, color: 'var(--text-3)' }}>
                    <span>{t.trial_count}</span>
                    {t.recruiting_count > 0 && (
                      <span style={{ color: '#16a34a', fontWeight: 600 }}>↑{t.recruiting_count}</span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 20 }}>

          {/* ── Charts row ── */}
          <div style={{ display: 'flex', gap: 20 }}>
            {/* Phase timeline */}
            <div className="card" style={{ flex: '2 1 0' }}>
              <div className="card-title">Primary completion timeline</div>
              <div className="card-subtitle">By phase · {readouts.length} years with data</div>
              {chartsLoading
                ? <div className="skeleton" style={{ height: 160 }} />
                : readouts.length > 0
                  ? <PhaseTimelineChart rows={readouts} />
                  : <p style={{ fontSize: 13, color: 'var(--text-4)' }}>No completion dates available</p>
              }
            </div>

            {/* Phase bar + status pie */}
            <div className="card" style={{ flex: '1 1 0' }}>
              <div className="card-title">Trials by phase</div>
              <div className="card-subtitle">All {stat.trial_count.toLocaleString()} trials</div>
              {chartsLoading
                ? <div className="skeleton" style={{ height: 160 }} />
                : <PhaseBarChart stat={stat} />
              }
            </div>

            {/* Status donut */}
            <div className="card" style={{ flex: '1 1 0' }}>
              <div className="card-title">Trial status</div>
              <div className="card-subtitle">
                {statusData.length > 0 && statusData.find(s => s.status === 'TERMINATED')
                  ? <span style={{ color: 'var(--accent)' }}>
                      {statusData.find(s => s.status === 'TERMINATED')!.trial_count} terminated
                    </span>
                  : 'No terminated trials'}
              </div>
              {chartsLoading
                ? <div className="skeleton" style={{ height: 160 }} />
                : <StatusDonut rows={statusData} />
              }
            </div>
          </div>

          {/* ── Conditions + Regions row ── */}
          <div style={{ display: 'flex', gap: 20 }}>
            {/* Top conditions */}
            <div className="card" style={{ flex: 1 }}>
              <div className="card-title">Top indications</div>
              <div className="card-subtitle">{conditions.length} conditions</div>
              {chartsLoading
                ? <div className="skeleton" style={{ height: 180 }} />
                : <ConditionsChart rows={conditions} />
              }
            </div>

            {/* Regions */}
            {regions.length > 0 && (
              <div className="card" style={{ flex: 1 }}>
                <div className="card-title">Trial sites by country</div>
                <div className="card-subtitle">Top {regions.length} countries</div>
                {chartsLoading
                  ? <div className="skeleton" style={{ height: 180 }} />
                  : <RegionsBarChart rows={regions} />
                }
              </div>
            )}
          </div>

          {/* ── Sponsor bar ── */}
          {sponsors.length > 0 && (
            <div className="card">
              <div className="card-title">Top sponsors</div>
              <div className="card-subtitle">By trial count</div>
              {chartsLoading
                ? <div className="skeleton" style={{ height: 120 }} />
                : sponsors.map(s => {
                    const max = sponsors[0]?.trial_count ?? 1
                    return (
                      <div key={s.sponsor} className="sponsor-row">
                        <div className="sponsor-name" title={s.sponsor}>{s.sponsor}</div>
                        <div className="sponsor-bar-track">
                          <div className="sponsor-bar-fill" style={{ width: `${(s.trial_count / max) * 100}%` }} />
                        </div>
                        <div className="sponsor-count">{s.trial_count}</div>
                      </div>
                    )
                  })
              }
            </div>
          )}

          {/* ── Trial list ── */}
          <div className="card">
            <div className="card-title" style={{ marginBottom: 16 }}>
              Trials {selectedTarget ? `— ${stat.modality} × ${selectedTarget}` : `— all ${stat.modality}`}
              {selectedTarget && (
                <button onClick={() => setSelectedTarget(null)} style={{
                  marginLeft: 10, background: 'none', border: 'none', cursor: 'pointer',
                  fontSize: 12, color: 'var(--text-4)', fontFamily: 'inherit',
                }}>✕ clear</button>
              )}
            </div>
            <CgtTrialList modality={stat.modality} target={selectedTarget ?? undefined} />
          </div>
        </div>
      </div>
    </div>
  )
}

/* ── Modality card ── */
function ModalityCard({ s, onClick }: { s: CgtStat; onClick: () => void }) {
  return (
    <button className="target-card" onClick={onClick}>
      <div className="target-card-name" style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 15 }}>
        <span>{MODALITY_ICON[s.modality] ?? '🧬'}</span>
        <span>{s.modality}</span>
      </div>
      <div className="target-stats">
        <div>
          <div className="target-stat-value">{s.trial_count.toLocaleString()}</div>
          <div className="target-stat-label">Trials</div>
        </div>
        <div>
          <div className="target-stat-value red">{s.phase3_count}</div>
          <div className="target-stat-label">Phase 3</div>
        </div>
        <div>
          <div className="target-stat-value green">{s.recruiting_count}</div>
          <div className="target-stat-label">Recruiting</div>
        </div>
      </div>
      {s.top_target && (
        <div className="target-top-drug">Top target: <strong>{s.top_target}</strong></div>
      )}
    </button>
  )
}

/* ── Landing page ── */
export function CgtPage({ initialModality }: { initialModality?: string }) {
  const [stats, setStats] = useState<CgtStat[]>([])
  const [loading, setLoading] = useState(true)
  const [selected, setSelected] = useState<string | null>(initialModality ?? null)

  useEffect(() => {
    fetchCgtStats().then(d => { setStats(d); setLoading(false) })
  }, [])

  useEffect(() => {
    if (initialModality) setSelected(initialModality)
  }, [initialModality])

  const selectedStat = stats.find(s => s.modality === selected)
  if (selected && selectedStat) {
    return <CgtDetail stat={selectedStat} onBack={() => setSelected(null)} />
  }

  const totalTrials = stats.reduce((s, r) => s + r.trial_count, 0)

  return (
    <div>
      <div className="page-heading">
        {loading
          ? <div className="skeleton" style={{ height: 28, width: 320 }} />
          : <>
              <h1>{totalTrials.toLocaleString()} CGT trials indexed</h1>
              <p>Cell therapy · Gene therapy · RNA therapy · Oncolytic virus</p>
            </>
        }
      </div>

      {CATEGORIES.map(category => {
        const catStats = stats.filter(s => s.category === category)
        if (catStats.length === 0 && !loading) return null

        // For Cell Therapy: group by cell_type, then render each group
        if (category === 'Cell Therapy') {
          const cellTypes = CELL_TYPE_ORDER.filter(ct =>
            catStats.some(s => s.cell_type === ct)
          )
          return (
            <div key={category} style={{ padding: '20px 28px 0' }}>
              <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-2)', textTransform: 'uppercase',
                letterSpacing: '.5px', marginBottom: 14, borderBottom: '2px solid var(--accent)',
                paddingBottom: 6, display: 'inline-block' }}>{category}</div>

              {loading
                ? <div className="targets-grid" style={{ padding: 0 }}>
                    {[...Array(6)].map((_, i) => <div key={i} className="skeleton" style={{ height: 130, borderRadius: 10 }} />)}
                  </div>
                : cellTypes.map(cellType => {
                    const group = catStats.filter(s => s.cell_type === cellType)
                    return (
                      <div key={cellType} style={{ marginBottom: 20 }}>
                        <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-3)',
                          textTransform: 'uppercase', letterSpacing: '.5px',
                          marginBottom: 8, marginTop: 12 }}>{cellType}</div>
                        <div className="targets-grid" style={{ padding: 0 }}>
                          {group.map(s => (
                            <ModalityCard key={s.modality} s={s} onClick={() => setSelected(s.modality)} />
                          ))}
                        </div>
                      </div>
                    )
                  })
              }
            </div>
          )
        }

        // Gene Therapy / RNA Therapy / Oncolytic Virus: flat grid
        return (
          <div key={category} style={{ padding: '20px 28px 0' }}>
            <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-2)', textTransform: 'uppercase',
              letterSpacing: '.5px', marginBottom: 14, borderBottom: '2px solid var(--indigo)',
              paddingBottom: 6, display: 'inline-block' }}>{category}</div>
            <div className="targets-grid" style={{ padding: 0, marginBottom: 8 }}>
              {loading
                ? [...Array(3)].map((_, i) => <div key={i} className="skeleton" style={{ height: 130, borderRadius: 10 }} />)
                : catStats.map(s => (
                    <ModalityCard key={s.modality} s={s} onClick={() => setSelected(s.modality)} />
                  ))
              }
            </div>
          </div>
        )
      })}
      <div style={{ height: 32 }} />
    </div>
  )
}
