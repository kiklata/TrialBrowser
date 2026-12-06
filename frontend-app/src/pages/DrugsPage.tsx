// Drugs listing page — landing shows top 5; search is the primary entry
import { useEffect, useState, useMemo } from 'react'
import type { DrugSummary } from '../api'
import { fetchDrugs } from '../api'

interface Props {
  onSelect: (drug: string) => void
}

const TOP_N = 5

export function DrugsPage({ onSelect }: Props) {
  const [drugs, setDrugs] = useState<DrugSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState('')

  useEffect(() => {
    fetchDrugs().then(d => { setDrugs(d); setLoading(false) })
  }, [])

  const filtered = useMemo(() => {
    if (!filter.trim()) return drugs
    const q = filter.trim().toLowerCase()
    return drugs.filter(d =>
      d.name.toLowerCase().includes(q) ||
      (d.targets || []).some(t => t.toLowerCase().includes(q)) ||
      (d.top_sponsor || '').toLowerCase().includes(q)
    )
  }, [drugs, filter])

  const showing = filter.trim() ? filtered.slice(0, 20) : drugs.slice(0, TOP_N)
  const totalTrials = drugs.reduce((s, d) => s + d.trial_count, 0)

  return (
    <div>
      <div className="page-heading">
        {loading
          ? <div className="skeleton" style={{ height: 28, width: 320 }} />
          : <>
              <h1>{drugs.length.toLocaleString()} drugs indexed</h1>
              <p>{totalTrials.toLocaleString()} total trials · use the search bar above, or filter below</p>
            </>
        }
      </div>

      {/* Local filter box */}
      <div style={{ padding: '0 28px 16px' }}>
        <div className="search-input-wrap" style={{ maxWidth: 420 }}>
          <input
            value={filter}
            onChange={e => setFilter(e.target.value)}
            placeholder="Filter by drug name or target…"
          />
        </div>
        {filter.trim() && (
          <p style={{ fontSize: 12, color: 'var(--text-4)', marginTop: 6 }}>
            {filtered.length.toLocaleString()} match{filtered.length !== 1 ? 'es' : ''} · showing {showing.length}
          </p>
        )}
      </div>

      <div className="targets-grid">
        {loading
          ? [...Array(5)].map((_, i) => (
              <div key={i} className="skeleton" style={{ height: 140, borderRadius: 10 }} />
            ))
          : showing.map(d => (
              <button key={d.name} className="target-card" onClick={() => onSelect(d.name)}>
                <div className="target-card-name">{d.name}</div>
                <div style={{ fontSize: 11, color: 'var(--accent)', fontWeight: 600, marginBottom: 8 }}>
                  {(d.targets || []).join(' · ')}
                </div>
                <div className="target-stats">
                  <div>
                    <div className="target-stat-value">{d.trial_count.toLocaleString()}</div>
                    <div className="target-stat-label">Trials</div>
                  </div>
                  <div>
                    <div className="target-stat-value red">{d.phase3_count}</div>
                    <div className="target-stat-label">Phase 3</div>
                  </div>
                  <div>
                    <div className="target-stat-value green">{d.recruiting_count}</div>
                    <div className="target-stat-label">Recruiting</div>
                  </div>
                </div>
                {d.top_sponsor && (
                  <div className="target-top-drug">
                    Top sponsor: <strong>{d.top_sponsor}</strong>
                  </div>
                )}
              </button>
            ))
        }
        {!loading && !filter.trim() && drugs.length > TOP_N && (
          <div style={{
            gridColumn: '1 / -1',
            textAlign: 'center',
            color: 'var(--text-4)',
            fontSize: 13,
            padding: '8px 0',
          }}>
            Showing top {TOP_N} by trial count — search above or filter here to find any of the {drugs.length.toLocaleString()} drugs
          </div>
        )}
      </div>
    </div>
  )
}
