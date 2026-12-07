// Target listing page — landing shows top 5; search is the primary entry
import { useEffect, useState, useMemo } from 'react'
import type { TargetSummary } from '../api'
import { fetchTargets } from '../api'

interface Props {
  onSelect: (topic: string) => void
  type?: 'target' | 'drug' | 'all'
}

const TOP_N = 5

export function TargetsPage({ onSelect, type = 'target' }: Props) {
  const [targets, setTargets] = useState<TargetSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState('')

  useEffect(() => {
    fetchTargets().then(t => { setTargets(t); setLoading(false) })
  }, [type])

  // Client-side filter across ALL targets (not just the top 5)
  const filtered = useMemo(() => {
    if (!filter.trim()) return targets
    const q = filter.trim().toLowerCase()
    return targets.filter(t =>
      t.topic.toLowerCase().includes(q) ||
      (t.full_name || '').toLowerCase().includes(q) ||
      (t.top_drug || '').toLowerCase().includes(q) ||
      (t.aliases || []).some(a => a.toLowerCase().includes(q))
    )
  }, [targets, filter])

  // Show top 5 when no filter; show matches when filtering
  const showing = filter.trim() ? filtered.slice(0, 20) : targets.slice(0, TOP_N)
  const totalTrials = targets.reduce((s, t) => s + t.trial_count, 0)
  const label = type === 'drug' ? 'drugs' : type === 'target' ? 'targets' : 'entries'

  return (
    <div>
      <div className="page-heading">
        {loading
          ? <div className="skeleton" style={{ height: 28, width: 320 }} />
          : <>
              <h1>{totalTrials.toLocaleString()} ongoing and finished trials</h1>
              <p>
                {targets.length.toLocaleString()} {label} indexed · use the search bar above, or filter below
              </p>
            </>
        }
      </div>

      {/* Local filter box */}
      <div style={{ padding: '0 28px 16px' }}>
        <div className="search-input-wrap" style={{ maxWidth: 420 }}>
          <input
            value={filter}
            onChange={e => setFilter(e.target.value)}
            placeholder={type === 'drug' ? 'Filter drugs…' : 'Filter targets…'}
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
          ? [...Array(4)].map((_, i) => (
              <div key={i} className="skeleton" style={{ height: 130, borderRadius: 10 }} />
            ))
          : showing.map(t => (
              <button key={t.topic} className="target-card" onClick={() => onSelect(t.topic)}>
                <div className="target-card-name">{t.topic}</div>
                {(t.subunit_count ?? 1) > 1 && (
                  <div style={{ fontSize: 11, color: 'var(--accent)', fontWeight: 600, marginBottom: 4 }}>
                    {t.family} · {t.subunit_count} subunits
                  </div>
                )}
                <div className="target-stats">
                  <div>
                    <div className="target-stat-value">{t.trial_count.toLocaleString()}</div>
                    <div className="target-stat-label">Trials</div>
                  </div>
                  <div>
                    <div className="target-stat-value red">{t.phase3_count}</div>
                    <div className="target-stat-label">Phase 3</div>
                  </div>
                  <div>
                    <div className="target-stat-value green">{t.recruiting_count}</div>
                    <div className="target-stat-label">Recruiting</div>
                  </div>
                </div>
                {t.top_drug && (
                  <div className="target-top-drug">
                    Top drug: <strong>{t.top_drug}</strong>
                  </div>
                )}
              </button>
            ))
        }
        {!loading && !filter.trim() && targets.length > TOP_N && (
          <div style={{
            gridColumn: '1 / -1',
            textAlign: 'center',
            color: 'var(--text-4)',
            fontSize: 13,
            padding: '8px 0',
          }}>
            Showing top {TOP_N} by trial count — search above to find any of the {targets.length.toLocaleString()} {label}
          </div>
        )}
      </div>
    </div>
  )
}
