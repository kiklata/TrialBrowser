// Readout completion bar chart — matches screenshot style
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell, ReferenceLine } from 'recharts'
import type { ReadoutRow } from '../types'

export function ReadoutChart({ rows }: { rows: ReadoutRow[] }) {
  const currentYear = new Date().getFullYear()
  const max = Math.max(...rows.map(r => r.count), 1)

  return (
    <ResponsiveContainer width="100%" height={170}>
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
          formatter={(v) => [v, 'Trials']}
          labelFormatter={(l) => `${l}`}
        />
        <ReferenceLine
          x={currentYear}
          stroke="var(--text-4)"
          strokeDasharray="3 3"
          strokeWidth={1}
        />
        <Bar dataKey="count" radius={[2, 2, 0, 0]} maxBarSize={28}>
          {rows.map(row => {
            const t = row.count / max
            const fill = row.year <= currentYear
              ? `rgb(${Math.round(192 - t * 39)},${Math.round(57 - t * 30)},${Math.round(43 - t * 16)})`
              : `rgb(${Math.round(252 - t * 60)},${Math.round(165 - t * 108)},${Math.round(154 - t * 111)})`
            return <Cell key={row.year} fill={fill} />
          })}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}
