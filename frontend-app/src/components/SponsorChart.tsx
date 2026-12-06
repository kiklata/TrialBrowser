// Sponsor horizontal bar chart — matches screenshot style
import type { SponsorRow } from '../types'

export function SponsorChart({ data }: { data: SponsorRow[] }) {
  const max = Math.max(...data.map(r => r.trial_count), 1)

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      {data.map(row => (
        <div key={row.sponsor} className="sponsor-row">
          <span className="sponsor-name" title={row.sponsor}>{row.sponsor}</span>
          <div className="sponsor-bar-track">
            <div className="sponsor-bar-fill" style={{ width: `${(row.trial_count / max) * 100}%` }} />
          </div>
          <span className="sponsor-count">{row.trial_count}</span>
        </div>
      ))}
    </div>
  )
}
