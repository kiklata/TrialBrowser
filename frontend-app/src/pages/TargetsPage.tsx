// Target listing page — only shows real targets (gene symbols / receptors)
import { useEffect, useState } from 'react'
import type { TargetSummary } from '../api'
import { fetchTargets } from '../api'

interface Props {
  onSelect: (topic: string) => void
  type?: 'target' | 'drug' | 'all'
}

export function TargetsPage({ onSelect, type = 'target' }: Props) {
  const [targets, setTargets] = useState<TargetSummary[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchTargets().then(t => { setTargets(t); setLoading(false) })
  }, [type])

  const totalTrials = targets.reduce((s, t) => s + t.trial_count, 0)

  return (
    <div>
      <div className="page-heading">
        {loading
          ? <div className="skeleton" style={{ height: 28, width: 320 }} />
          : <>
              <h1>{totalTrials.toLocaleString()} ongoing and finished trials</h1>
              <p>
                {targets.length} {type === 'drug' ? 'drugs' : type === 'target' ? 'targets' : 'entries'} indexed
                · click to explore landscape
              </p>
            </>
        }
      </div>

      <div className="targets-grid">
        {loading
          ? [...Array(4)].map((_, i) => (
              <div key={i} className="skeleton" style={{ height: 130, borderRadius: 10 }} />
            ))
          : targets.map(t => (
              <button key={t.topic} className="target-card" onClick={() => onSelect(t.topic)}>
                <div className="target-card-name">{t.topic}</div>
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
      </div>
    </div>
  )
}
