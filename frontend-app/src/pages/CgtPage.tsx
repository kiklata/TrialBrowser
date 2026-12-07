// CGT (Cell & Gene Therapy) tab — modality landing + detail view
import { useEffect, useState } from 'react'
import { fetchCgtStats, fetchCgtTargets, fetchCgtTrials } from '../api'
import type { CgtStat, CgtTargetRow, CgtTrial } from '../types'

// Modality display config
const MODALITY_META: Record<string, { icon: string; color: string; group: string }> = {
  'CAR-T':          { icon: '🧬', color: '#dc2626', group: 'Cell Therapy' },
  'TCR-T':          { icon: '🔬', color: '#b91c1c', group: 'Cell Therapy' },
  'TIL':            { icon: '💊', color: '#ef4444', group: 'Cell Therapy' },
  'NK':             { icon: '🛡️', color: '#f97316', group: 'Cell Therapy' },
  'CAR-NK':         { icon: '⚡', color: '#ea580c', group: 'Cell Therapy' },
  'HSC':            { icon: '🌱', color: '#16a34a', group: 'Cell Therapy' },
  'Other Cell':     { icon: '🔵', color: '#6b7280', group: 'Cell Therapy' },
  'AAV':            { icon: '🧪', color: '#7c3aed', group: 'Gene Therapy' },
  'Lentiviral':     { icon: '🔗', color: '#5b21b6', group: 'Gene Therapy' },
  'CRISPR':         { icon: '✂️', color: '#4f46e5', group: 'Gene Therapy' },
  'siRNA':          { icon: '📡', color: '#0369a1', group: 'RNA Therapy' },
  'ASO':            { icon: '📋', color: '#0284c7', group: 'RNA Therapy' },
  'mRNA':           { icon: '💉', color: '#0891b2', group: 'RNA Therapy' },
  'Oncolytic Virus':{ icon: '🦠', color: '#059669', group: 'Oncolytic Virus' },
}

const GROUPS = ['Cell Therapy', 'Gene Therapy', 'RNA Therapy', 'Oncolytic Virus']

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

interface TrialListProps {
  modality?: string
  target?: string
}

function CgtTrialList({ modality, target }: TrialListProps) {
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
    if (sort === k) { setSortDir(d => d === 'desc' ? 'asc' : 'desc') }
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

/* ── Detail view: modality → target antigen breakdown + trials ── */
interface DetailProps {
  modality: string
  stat: CgtStat
  onBack: () => void
}

function CgtDetail({ modality, stat, onBack }: DetailProps) {
  const [targets, setTargets] = useState<CgtTargetRow[]>([])
  const [selectedTarget, setSelectedTarget] = useState<string | null>(null)
  const meta = MODALITY_META[modality] ?? { icon: '🧬', color: '#6b7280', group: '' }

  useEffect(() => {
    fetchCgtTargets(modality).then(setTargets)
  }, [modality])

  return (
    <div style={{ padding: '24px 28px' }}>
      <button onClick={onBack} style={{
        background: 'none', border: '1px solid var(--border)', borderRadius: 6,
        padding: '5px 12px', cursor: 'pointer', fontSize: 13, color: 'var(--text-2)',
        fontFamily: 'inherit', marginBottom: 16,
      }}>← Back</button>

      <div className="page-heading" style={{ padding: 0, marginBottom: 20 }}>
        <h1>{meta.icon} {modality}</h1>
        <p>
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
                <div
                  key={t.target_antigen}
                  onClick={() => setSelectedTarget(selectedTarget === t.target_antigen ? null : t.target_antigen)}
                  style={{
                    display: 'flex', justifyContent: 'space-between', alignItems: 'center',
                    padding: '7px 10px', borderRadius: 6, cursor: 'pointer', marginBottom: 2,
                    background: selectedTarget === t.target_antigen ? 'var(--accent-lt)' : 'transparent',
                    transition: 'background .1s',
                  }}
                >
                  <span style={{
                    fontWeight: 600, fontSize: 13,
                    color: selectedTarget === t.target_antigen ? 'var(--accent)' : 'var(--text-1)',
                  }}>{t.target_antigen}</span>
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

        <div style={{ flex: 1, minWidth: 0 }}>
          <div className="card">
            <div className="card-title" style={{ marginBottom: 16 }}>
              Trials {selectedTarget ? `— ${modality} × ${selectedTarget}` : `— all ${modality}`}
              {selectedTarget && (
                <button onClick={() => setSelectedTarget(null)} style={{
                  marginLeft: 10, background: 'none', border: 'none', cursor: 'pointer',
                  fontSize: 12, color: 'var(--text-4)', fontFamily: 'inherit',
                }}>✕ clear</button>
              )}
            </div>
            <CgtTrialList modality={modality} target={selectedTarget ?? undefined} />
          </div>
        </div>
      </div>
    </div>
  )
}

/* ── Landing: modality cards grouped by category ── */
interface Props {
  initialModality?: string
}

export function CgtPage({ initialModality }: Props) {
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
    return <CgtDetail modality={selected} stat={selectedStat} onBack={() => setSelected(null)} />
  }

  const totalTrials = stats.reduce((s, r) => s + r.trial_count, 0)

  return (
    <div>
      <div className="page-heading">
        {loading
          ? <div className="skeleton" style={{ height: 28, width: 320 }} />
          : <>
              <h1>{totalTrials.toLocaleString()} CGT trials indexed</h1>
              <p>Cell therapy · Gene therapy · RNA therapy · Oncolytic virus — click any modality to explore</p>
            </>
        }
      </div>

      {GROUPS.map(group => {
        const groupStats = stats.filter(s => (MODALITY_META[s.modality]?.group ?? 'Other') === group)
        if (groupStats.length === 0 && !loading) return null
        return (
          <div key={group} style={{ padding: '20px 28px 0' }}>
            <div style={{ fontSize: 11, fontWeight: 700, color: 'var(--text-3)', textTransform: 'uppercase',
              letterSpacing: '.6px', marginBottom: 10 }}>{group}</div>
            <div className="targets-grid" style={{ padding: 0, marginBottom: 8 }}>
              {loading
                ? [...Array(3)].map((_, i) => <div key={i} className="skeleton" style={{ height: 130, borderRadius: 10 }} />)
                : groupStats.map(s => {
                    const meta = MODALITY_META[s.modality] ?? { icon: '🧬', color: '#6b7280' }
                    return (
                      <button key={s.modality} className="target-card" onClick={() => setSelected(s.modality)}>
                        <div className="target-card-name" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                          <span>{meta.icon}</span>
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
                          <div className="target-top-drug">
                            Top target: <strong>{s.top_target}</strong>
                          </div>
                        )}
                      </button>
                    )
                  })
              }
            </div>
          </div>
        )
      })}
    </div>
  )
}

