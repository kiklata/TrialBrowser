// Readout completion chart — stacked bars by phase, red intensity scale
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, ReferenceLine, Legend } from 'recharts'
import type { ReadoutRow } from '../types'

const SEGMENTS = [
  { key: 'phase1',        label: 'Ph 1',   fill: '#fecaca' },
  { key: 'phase2',        label: 'Ph 2',   fill: '#f87171' },
  { key: 'phase3',        label: 'Ph 3',   fill: '#dc2626' },
  { key: 'phase4',        label: 'Ph 4',   fill: '#991b1b' },
  { key: 'no_phase',      label: 'No ph',  fill: '#e2e8f0' },
  { key: 'observational', label: 'Obs.',   fill: '#94a3b8' },
] as const

export function ReadoutChart({ rows }: { rows: ReadoutRow[] }) {
  const currentYear = new Date().getFullYear()

  return (
    <ResponsiveContainer width="100%" height={190}>
      <BarChart data={rows} margin={{ top: 8, right: 4, bottom: 0, left: -18 }} barCategoryGap="20%">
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
        />
        <Tooltip
          cursor={{ fill: 'var(--border-2)' }}
          contentStyle={{
            border: '1px solid var(--border)',
            borderRadius: 8,
            fontSize: 12,
            boxShadow: 'var(--shadow-md)',
          }}
        />
        <Legend wrapperStyle={{ fontSize: 11 }} iconSize={8} />
        <ReferenceLine x={currentYear} stroke="var(--text-4)" strokeDasharray="3 3" strokeWidth={1} />
        {SEGMENTS.map(seg => (
          <Bar
            key={seg.key}
            dataKey={seg.key}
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
