// Region distribution bar chart — horizontal bars, HSL gradient, % labels
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell, LabelList } from 'recharts'
import type { RegionRow } from '../types'

export function RegionChart({ rows }: { rows: RegionRow[] }) {
  if (!rows.length) return (
    <p style={{ color: 'var(--text-4)', fontSize: 13 }}>Region data loading…</p>
  )
  const total = rows.reduce((s, r) => s + r.count, 0)
  const max = rows[0].count

  const data = rows.map(r => ({
    country: r.country,
    count: r.count,
    pct: `${((r.count / total) * 100).toFixed(0)}%`,
  }))

  // Truncate long country names for axis label, full name in tooltip
  const formatCountry = (s: string) => s.length > 16 ? s.slice(0, 14) + '…' : s

  return (
    <ResponsiveContainer width="100%" height={Math.max(140, rows.length * 24)}>
      <BarChart
        data={data}
        layout="vertical"
        margin={{ top: 2, right: 54, bottom: 2, left: 4 }}
      >
        <XAxis type="number" tick={{ fontSize: 10, fill: 'var(--text-4)' }} axisLine={false} tickLine={false} />
        <YAxis
          type="category"
          dataKey="country"
          tickFormatter={formatCountry}
          tick={{ fontSize: 11, fill: 'var(--text-2)' }}
          axisLine={false}
          tickLine={false}
          width={110}
          interval={0}
        />
        <Tooltip
          cursor={{ fill: 'var(--border-2)' }}
          contentStyle={{ border: '1px solid var(--border)', borderRadius: 8, fontSize: 12 }}
          formatter={(v: number, _: string, props: { payload?: { pct?: string } }) =>
            [`${v.toLocaleString()} (${props.payload?.pct ?? ''})`, 'Trials']
          }
          labelFormatter={(label: string) => label}
        />
        <Bar dataKey="count" radius={[0, 3, 3, 0]} maxBarSize={16}>
          <LabelList
            dataKey="pct"
            position="right"
            style={{ fontSize: 10, fill: 'var(--text-3)' }}
          />
          {data.map((r, i) => {
            const t = r.count / max
            // HSL: hue=0 (red), saturation 80%, lightness 65%→30%
            const l = Math.round(65 - t * 35)
            return <Cell key={r.country} fill={`hsl(0,80%,${l}%)`} />
          })}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}
