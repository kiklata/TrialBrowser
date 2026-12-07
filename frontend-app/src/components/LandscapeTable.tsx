// Heatmap table: drugs × phases — Claude Design style
// Heat color normalized per column (each phase independently)
import type { LandscapeRow } from '../types'

const PHASE_COLS = [
  { key: 'phase1',        label: 'Phase 1' },
  { key: 'phase2',        label: 'Phase 2' },
  { key: 'phase3',        label: 'Phase 3' },
  { key: 'phase4',        label: 'Phase 4' },
  { key: 'no_phase',      label: 'No phase' },
  { key: 'observational', label: 'Observational' },
] as const

type PhaseKey = typeof PHASE_COLS[number]['key']

// Interpolate between light pink and deep red
function heatColor(count: number, max: number): [string, string] {
  if (!max) return ['transparent', '#7f1d1d']
  const t = Math.min(count / max, 1)
  // light: rgb(254,226,226)  dark: rgb(153,27,27)
  const r = Math.round(254 - t * (254 - 153))
  const g = Math.round(226 - t * (226 - 27))
  const b = Math.round(226 - t * (226 - 27))
  const textLight = t < 0.5
  return [`rgb(${r},${g},${b})`, textLight ? '#7f1d1d' : '#fff']
}

function HeatCell({ value, max }: { value: number; max: number }) {
  if (!value) return <td><span className="dot">·</span></td>
  const [bg, fg] = heatColor(value, max)
  return (
    <td>
      <span className="heat-cell" style={{ background: bg, color: fg }}>
        {value}
      </span>
    </td>
  )
}

interface Props {
  rows: LandscapeRow[]
  onDrugClick?: (drug: string) => void
}

export function LandscapeTable({ rows, onDrugClick }: Props) {
  // Per-column max — normalize each phase independently
  const colMax: Record<PhaseKey, number> = {
    phase1:        Math.max(...rows.map(r => r.phase1), 1),
    phase2:        Math.max(...rows.map(r => r.phase2), 1),
    phase3:        Math.max(...rows.map(r => r.phase3), 1),
    phase4:        Math.max(...rows.map(r => r.phase4), 1),
    no_phase:      Math.max(...rows.map(r => r.no_phase), 1),
    observational: Math.max(...rows.map(r => r.observational), 1),
  }

  return (
    <div style={{ overflowX: 'auto' }}>
      <table className="landscape-table">
        <thead>
          <tr>
            <th style={{ width: '30%' }}>Drug</th>
            {PHASE_COLS.map(c => <th key={c.key}>{c.label}</th>)}
            <th>Total</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(row => (
            <tr key={row.drug}>
              <td>
                {onDrugClick ? (
                  <button
                    onClick={() => onDrugClick(row.drug)}
                    style={{
                      color: 'var(--indigo)', cursor: 'pointer',
                      background: 'none', border: 'none',
                      font: 'inherit', padding: 0, textAlign: 'left',
                    }}
                  >
                    {row.drug}
                  </button>
                ) : row.drug}
              </td>
              {PHASE_COLS.map(c => (
                <HeatCell key={c.key} value={row[c.key]} max={colMax[c.key]} />
              ))}
              <td style={{ fontWeight: 700, color: 'var(--text-1)' }}>{row.total}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
