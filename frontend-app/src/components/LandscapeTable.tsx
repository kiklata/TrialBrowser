// Heatmap table: drugs × phases — Claude Design style
import type { LandscapeRow } from '../types'

// Interpolate between light pink and deep red
function heatColor(count: number, max: number): string {
  if (!count) return 'transparent'
  const t = Math.min(count / max, 1)
  // light: rgb(254,226,226)  dark: rgb(153,27,27)
  const r = Math.round(254 - t * (254 - 153))
  const g = Math.round(226 - t * (226 - 27))
  const b = Math.round(226 - t * (226 - 27))
  const textLight = t < 0.5
  return `rgb(${r},${g},${b})|${textLight ? '#7f1d1d' : '#fff'}`
}

function HeatCell({ value, max }: { value: number; max: number }) {
  if (!value) return <td><span className="dot">·</span></td>
  const [bg, fg] = heatColor(value, max).split('|')
  return (
    <td>
      <span className="heat-cell" style={{ background: bg, color: fg }}>
        {value}
      </span>
    </td>
  )
}

export function LandscapeTable({ rows }: { rows: LandscapeRow[] }) {
  const max = Math.max(...rows.map(r => r.total), 1)

  return (
    <div style={{ overflowX: 'auto' }}>
      <table className="landscape-table">
        <thead>
          <tr>
            <th style={{ width: '30%' }}>Drug</th>
            <th>Phase 1</th>
            <th>Phase 2</th>
            <th>Phase 3</th>
            <th>Phase 4</th>
            <th>No phase</th>
            <th>Observational</th>
            <th>Total</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(row => (
            <tr key={row.drug}>
              <td>{row.drug}</td>
              <HeatCell value={row.phase1} max={max} />
              <HeatCell value={row.phase2} max={max} />
              <HeatCell value={row.phase3} max={max} />
              <HeatCell value={row.phase4} max={max} />
              <HeatCell value={row.no_phase} max={max} />
              <HeatCell value={row.observational} max={max} />
              <td style={{ fontWeight: 700, color: 'var(--text-1)' }}>{row.total}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
