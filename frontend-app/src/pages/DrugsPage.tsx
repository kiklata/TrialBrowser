// Drugs listing page — shows canonical drugs from ChEMBL
import { useEffect, useState } from 'react'
import type { DrugSummary } from '../api'
import { fetchDrugs } from '../api'

interface Props {
  onSelect: (drug: string) => void
}

export function DrugsPage({ onSelect }: Props) {
  const [drugs, setDrugs] = useState<DrugSummary[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchDrugs().then(d => { setDrugs(d); setLoading(false) })
  }, [])

  const totalTrials = drugs.reduce((s, d) => s + d.trial_count, 0)

  return (
    <div>
      <div className="page-heading">
        {loading
          ? <div className="skeleton" style={{ height: 28, width: 320 }} />
          : <>
              <h1>{drugs.length} drugs indexed</h1>
              <p>{totalTrials.toLocaleString()} total trials · click a drug to explore its landscape</p>
            </>
        }
      </div>

      <div className="targets-grid">
        {loading
          ? [...Array(6)].map((_, i) => (
              <div key={i} className="skeleton" style={{ height: 140, borderRadius: 10 }} />
            ))
          : drugs.map(d => (
              <button key={d.name} className="target-card" onClick={() => onSelect(d.name)}>
                <div className="target-card-name">{d.name}</div>

                {/* Targets + mechanism */}
                <div style={{ fontSize: 11, color: 'var(--accent)', fontWeight: 600, marginBottom: 8 }}>
                  {d.targets.join(' · ')}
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
      </div>
    </div>
  )
}
