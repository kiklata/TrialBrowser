// Region distribution bar chart — horizontal bars, top countries
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts'
import type { RegionRow } from '../types'

export function RegionChart({ rows }: { rows: RegionRow[] }) {
  if (!rows.length) return (
    <p style={{ color: 'var(--text-4)', fontSize: 13 }}>
      Region data loading…
    </p>
  )
  const max = rows[0].count

  return (
    <ResponsiveContainer width="100%" height={Math.max(140, rows.length * 22)}>
      <BarChart
        data={rows}
        layout="vertical"
        margin={{ top: 2, right: 40, bottom: 2, left: 100 }}
      >
        <XAxis type="number" tick={{ fontSize: 10, fill: 'var(--text-4)' }} axisLine={false} tickLine={false} />
        <YAxis
          type="category"
          dataKey="country"
          tick={{ fontSize: 11, fill: 'var(--text-2)' }}
          axisLine={false}
          tickLine={false}
          width={96}
        />
        <Tooltip
          cursor={{ fill: 'var(--border-2)' }}
          contentStyle={{ border: '1px solid var(--border)', borderRadius: 8, fontSize: 12 }}
          formatter={(v) => [v, 'Trials']}
        />
        <Bar dataKey="count" radius={[0, 3, 3, 0]} maxBarSize={16}>
          {rows.map(r => {
            const t = r.count / max
            const red = Math.round(220 - t * 70)
            return <Cell key={r.country} fill={`rgb(${red},38,38)`} />
          })}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}
