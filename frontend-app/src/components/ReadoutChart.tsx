// Readout completion chart — stacked bars by phase, custom tooltip with year total
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, ReferenceLine, Legend } from 'recharts'
import type { ReadoutRow } from '../types'

const SEGMENTS = [
  { key: 'phase1',        label: 'Phase 1',        fill: '#fecaca' },
  { key: 'phase2',        label: 'Phase 2',        fill: '#f87171' },
  { key: 'phase3',        label: 'Phase 3',        fill: '#dc2626' },
  { key: 'phase4',        label: 'Phase 4',        fill: '#991b1b' },
  { key: 'no_phase',      label: 'No phase',       fill: '#e2e8f0' },
  { key: 'observational', label: 'Observational',  fill: '#94a3b8' },
] as const

type SegKey = typeof SEGMENTS[number]['key']

interface TooltipPayloadItem {
  name: string
  value: number
  color: string
}

function CustomTooltip({ active, payload, label }: {
  active?: boolean
  payload?: TooltipPayloadItem[]
  label?: number
}) {
  if (!active || !payload?.length) return null
  const total = payload.reduce((s, p) => s + (p.value ?? 0), 0)
  const currentYear = new Date().getFullYear()
  const isFuture = (label ?? 0) > currentYear
  return (
    <div style={{
      background: 'var(--surface)', border: '1px solid var(--border)',
      borderRadius: 8, padding: '10px 14px', fontSize: 12,
      boxShadow: 'var(--shadow-md)', minWidth: 160,
    }}>
      <div style={{ fontWeight: 700, marginBottom: 6, color: 'var(--text-1)' }}>
        {label}{isFuture ? ' (projected)' : ''}
      </div>
      {[...payload].reverse().map(p => p.value > 0 && (
        <div key={p.name} style={{ display: 'flex', justifyContent: 'space-between', gap: 16, color: 'var(--text-2)', marginBottom: 2 }}>
          <span style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
            <span style={{ width: 8, height: 8, borderRadius: 2, background: p.color, display: 'inline-block' }} />
            {p.name}
          </span>
          <span style={{ fontWeight: 600 }}>{p.value.toLocaleString()}</span>
        </div>
      ))}
      <div style={{ borderTop: '1px solid var(--border)', marginTop: 6, paddingTop: 5, fontWeight: 700, display: 'flex', justifyContent: 'space-between' }}>
        <span>Total</span>
        <span>{total.toLocaleString()}</span>
      </div>
    </div>
  )
}

export function ReadoutChart({ rows }: { rows: ReadoutRow[] }) {
  const currentYear = new Date().getFullYear()

  return (
    <ResponsiveContainer width="100%" height={200}>
      <BarChart data={rows} margin={{ top: 4, right: 4, bottom: 0, left: -18 }} barCategoryGap="20%">
        <XAxis
          dataKey="year"
          tick={{ fontSize: 10, fill: 'var(--text-4)' }}
          axisLine={false}
          tickLine={false}
          interval="preserveStartEnd"
        />
        <YAxis
          tick={{ fontSize: 10, fill: 'var(--text-4)' }}
          axisLine={false}
          tickLine={false}
          width={28}
          tickFormatter={(v: number) => v >= 1000 ? `${(v/1000).toFixed(0)}k` : String(v)}
        />
        <Tooltip content={<CustomTooltip />} cursor={{ fill: 'var(--border-2)' }} />
        <Legend
          wrapperStyle={{ fontSize: 10, paddingTop: 4 }}
          iconSize={8}
          verticalAlign="bottom"
          align="center"
        />
        <ReferenceLine
          x={currentYear}
          stroke="var(--text-3)"
          strokeDasharray="3 3"
          strokeWidth={1}
          label={{ value: 'now', position: 'top', fontSize: 9, fill: 'var(--text-4)' }}
        />
        {SEGMENTS.map(seg => (
          <Bar
            key={seg.key}
            dataKey={seg.key as SegKey}
            name={seg.label}
            stackId="phase"
            fill={seg.fill}
            radius={seg.key === 'observational' ? [2, 2, 0, 0] : undefined}
          />
        ))}
      </BarChart>
    </ResponsiveContainer>
  )
}
