// Paginated trials list with filters + full-text search + sortable headers
import { useState, useEffect } from 'react'
import { fetchTrials } from '../api'
import type { Trial, TrialsResponse } from '../types'

function PhaseBadge({ phase }: { phase: string | null }) {
  if (!phase) return null
  const label = phase.replace('PHASE', 'Ph ').replace('_', '/')
  return <span className="badge badge-phase">{label}</span>
}

function StatusBadge({ status }: { status: string | null }) {
  if (!status) return null
  const map: Record<string, string> = {
    RECRUITING:            'badge-recruiting',
    COMPLETED:             'badge-completed',
    NOT_YET_RECRUITING:    'badge-not_yet',
    ACTIVE_NOT_RECRUITING: 'badge-active',
    TERMINATED:            'badge-terminated',
  }
  const cls = map[status] ?? 'badge-default'
  const label = status.replace(/_/g, ' ').toLowerCase().replace(/\b\w/g, c => c.toUpperCase())
  return <span className={`badge ${cls}`}>{label}</span>
}

interface Props {
  target?: string
  drug?: string
  search?: string
  sponsorOverride?: string
}

const PHASES   = ['', '1', '2', '3', '4']
const STATUSES = ['', 'RECRUITING', 'COMPLETED', 'NOT_YET_RECRUITING', 'ACTIVE_NOT_RECRUITING', 'TERMINATED']

type SortKey = 'nct_id' | 'completion' | 'enrollment' | 'title' | 'status' | 'phase'

const SORTABLE: { key: SortKey; label: string }[] = [
  { key: 'nct_id',     label: 'Trial' },
  { key: 'phase',      label: 'Phase' },
  { key: 'status',     label: 'Status' },
  { key: 'completion', label: 'Completion' },
  { key: 'enrollment', label: 'N' },
]

export function TrialsList({ target, drug, search: searchProp, sponsorOverride }: Props) {
  const [data,       setData]       = useState<TrialsResponse | null>(null)
  const [loading,    setLoading]    = useState(false)
  const [phase,      setPhase]      = useState('')
  const [status,     setStatus]     = useState('')
  const [drugFilter, setDrugFilter] = useState('')
  const [sponsor,    setSponsor]    = useState(sponsorOverride ?? '')
  const [search,     setSearch]     = useState(searchProp ?? '')
  const [page,       setPage]       = useState(1)
  const [sort,       setSort]       = useState<SortKey>('completion')
  const [sortDir,     setSortDir]    = useState<'asc' | 'desc'>('desc')

  // Auto-load when target/drug/sponsor props arrive (e.g. clicking target card → Trials view)
  useEffect(() => {
    if (target || drug || sponsorOverride) {
      load(1, '', '', '', sponsorOverride ?? '', searchProp ?? '')
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [target, drug, sponsorOverride])

  // When the parent passes a new searchProp (Trials tab top bar), auto-load
  useEffect(() => {
    if (searchProp !== undefined) {
      setSearch(searchProp)
      load(1, phase, status, drugFilter, sponsor, searchProp)
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchProp])

  const load = async (p = 1, ph = phase, st = status, dr = drugFilter, sp = sponsor, sr = search) => {
    setLoading(true)
    const res = await fetchTrials({
      target:  target  || undefined,
      drug:    drug    || dr || undefined,
      phase:   ph || undefined,
      status:  st || undefined,
      sponsor: sp || undefined,
      search:  sr || undefined,
      page:    p,
      page_size: 20,
      sort,
      sort_dir: sortDir,
    })
    setData(res)
    setPage(p)
    setLoading(false)
  }

  const apply = () => load(1)

  const toggleSort = (key: SortKey) => {
    if (sort === key) {
      setSortDir(d => d === 'desc' ? 'asc' : 'desc')
      setTimeout(() => load(1), 0)
    } else {
      setSort(key)
      setSortDir('desc')
      setTimeout(() => { }, 0)
    }
    // reload after state updates
    setTimeout(() => load(1), 0)
  }

  const totalPages = data ? Math.ceil(data.total / data.page_size) : 0

  const SortIcon = ({ k }: { k: SortKey }) => (
    <span style={{ fontSize: 9, marginLeft: 3, color: sort === k ? 'var(--accent)' : 'var(--text-4)' }}>
      {sort === k ? (sortDir === 'desc' ? '▼' : '▲') : '⇅'}
    </span>
  )

  return (
    <div>
      <div className="filter-bar">
        <select value={phase} onChange={e => setPhase(e.target.value)}>
          {PHASES.map(p => <option key={p} value={p}>{p ? `Phase ${p}` : 'All phases'}</option>)}
        </select>
        <select value={status} onChange={e => setStatus(e.target.value)}>
          {STATUSES.map(s => <option key={s} value={s}>{s || 'All statuses'}</option>)}
        </select>
        <input placeholder="Drug name…" value={drugFilter}
          onChange={e => setDrugFilter(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && apply()}
          style={{ width: 130 }} />
        <input placeholder="Sponsor…" value={sponsor}
          onChange={e => setSponsor(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && apply()}
          style={{ width: 150 }} />
        <input placeholder="Full-text search…" value={search}
          onChange={e => setSearch(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && apply()}
          style={{ width: 180 }} />
        <button className="btn-filter" onClick={apply}>Search</button>
      </div>

      {loading && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {[...Array(5)].map((_, i) => (
            <div key={i} className="skeleton" style={{ height: 48, borderRadius: 6 }} />
          ))}
        </div>
      )}

      {data && !loading && (
        <>
          <p className="trials-count">{data.total.toLocaleString()} trials</p>
          <table className="trials-table">
            <thead>
              <tr>
                <th className="sortable" onClick={() => toggleSort('nct_id')}>
                  Trial <SortIcon k="nct_id" />
                </th>
                <th className="sortable" onClick={() => toggleSort('phase')}>
                  Phase <SortIcon k="phase" />
                </th>
                <th className="sortable" onClick={() => toggleSort('status')}>
                  Status <SortIcon k="status" />
                </th>
                <th>Sponsor</th>
                <th className="sortable" onClick={() => toggleSort('completion')}>
                  Completion <SortIcon k="completion" />
                </th>
                <th className="sortable" style={{ textAlign: 'right' }} onClick={() => toggleSort('enrollment')}>
                  N <SortIcon k="enrollment" />
                </th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((t: Trial) => (
                <tr key={t.nct_id}>
                  <td style={{ maxWidth: 360 }}>
                    <a className="nct-id" href={`https://clinicaltrials.gov/study/${t.nct_id}`} target="_blank" rel="noreferrer">
                      {t.nct_id}
                    </a>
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

      {!data && !loading && (
        <p style={{ color: 'var(--text-4)', fontSize: 13 }}>Use the filters above to browse trials.</p>
      )}
    </div>
  )
}
