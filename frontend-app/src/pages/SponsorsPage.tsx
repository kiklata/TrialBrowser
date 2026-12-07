// Sponsors landing page — top 5 sponsors + local filter, same logic as Drugs/Targets
import { useEffect, useState, useMemo } from 'react'
import { fetchTopSponsors } from '../api'

interface TopSponsor {
  sponsor: string
  trial_count: number
  phase3_count: number
  recruiting_count: number
  drug_count: number
}

interface Props {
  onSelect: (name: string) => void
}

const TOP_N = 5

export function SponsorsPage({ onSelect }: Props) {
  const [sponsors, setSponsors] = useState<TopSponsor[]>([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState('')

  useEffect(() => {
    fetchTopSponsors(100).then(s => { setSponsors(s); setLoading(false) })
  }, [])

  const filtered = useMemo(() => {
    if (!filter.trim()) return sponsors
    const q = filter.trim().toLowerCase()
    return sponsors.filter(s => s.sponsor.toLowerCase().includes(q))
  }, [sponsors, filter])

  const showing = filter.trim() ? filtered.slice(0, 20) : sponsors.slice(0, TOP_N)

  return (
    <div>
      <div className="page-heading">
        {loading
          ? <div className="skeleton" style={{ height: 28, width: 320 }} />
          : <>
              <h1>Top sponsors by trial count</h1>
              <p>Search above, or filter the top 100 below</p>
            </>
        }
      </div>

      <div style={{ padding: '0 28px 16px' }}>
        <div className="search-input-wrap" style={{ maxWidth: 420 }}>
          <input
            value={filter}
            onChange={e => setFilter(e.target.value)}
            placeholder="Filter sponsors…"
          />
        </div>
        {filter.trim() && (
          <p style={{ fontSize: 12, color: 'var(--text-4)', marginTop: 6 }}>
            {filtered.length} match{filtered.length !== 1 ? 'es' : ''} · showing {showing.length}
          </p>
        )}
      </div>

      <div className="targets-grid">
        {loading
          ? [...Array(5)].map((_, i) => (
              <div key={i} className="skeleton" style={{ height: 140, borderRadius: 10 }} />
            ))
          : showing.map(s => (
              <button key={s.sponsor} className="target-card" onClick={() => onSelect(s.sponsor)}>
                <div className="target-card-name" style={{ fontSize: 15 }}>{s.sponsor}</div>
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
                <div className="target-top-drug">
                  {s.drug_count.toLocaleString()} drugs indexed
                </div>
              </button>
            ))
        }
      </div>
    </div>
  )
}
