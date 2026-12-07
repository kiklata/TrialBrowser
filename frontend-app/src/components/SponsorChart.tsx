// Sponsor horizontal bar chart — with percentage labels
import type { SponsorRow } from '../types'

export function SponsorChart({ data, totalTrials }: { data: SponsorRow[]; totalTrials?: number }) {
  const max = Math.max(...data.map(r => r.trial_count), 1)
  const total = totalTrials ?? data.reduce((s, r) => s + r.trial_count, 0)

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      {data.map(row => (
        <div key={row.sponsor} className="sponsor-row">
          <span className="sponsor-name" title={row.sponsor}>{row.sponsor}</span>
          <div className="sponsor-bar-track">
            <div className="sponsor-bar-fill" style={{ width: `${(row.trial_count / max) * 100}%` }} />
          </div>
          <span className="sponsor-count">{row.trial_count}</span>
          <span style={{ width: 32, textAlign: 'right', fontSize: 11, color: 'var(--text-4)' }}>
            {((row.trial_count / total) * 100).toFixed(0)}%
          </span>
        </div>
      ))}
    </div>
  )
}
