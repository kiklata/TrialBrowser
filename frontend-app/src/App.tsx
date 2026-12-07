import { useState, useEffect } from 'react'
import { PieChart, Pie, Cell, Legend, Tooltip as ReTooltip, LineChart, Line, XAxis, YAxis, Tooltip as RTooltip, ResponsiveContainer, ReferenceLine } from 'recharts'
import { fetchLandscape, fetchSponsors, fetchReadouts, fetchTargets, fetchRegions, fetchStatus, fetchConditions, fetchDrugClasses } from './api'
import { LandscapeTable } from './components/LandscapeTable'
import { SponsorChart } from './components/SponsorChart'
import { ReadoutChart } from './components/ReadoutChart'
import { RegionChart } from './components/RegionChart'
import { TrialsList } from './components/TrialsList'
import { TargetsPage } from './pages/TargetsPage'
import { DrugsPage } from './pages/DrugsPage'
import { DrugDetailPage } from './pages/DrugDetailPage'
import { SponsorsDetailPage } from './pages/SponsorsDetailPage'
import { SponsorsPage } from './pages/SponsorsPage'
import { CgtPage } from './pages/CgtPage'
import type { LandscapeRow, SponsorRow, ReadoutRow, RegionRow } from './types'
import './index.css'

/* ── Status donut ──────────────────────────────────── */
const STATUS_COLORS: Record<string, string> = {
  RECRUITING:            '#16a34a',
  COMPLETED:             '#6b7280',
  ACTIVE_NOT_RECRUITING: '#3b82f6',
  NOT_YET_RECRUITING:    '#f59e0b',
  TERMINATED:            '#dc2626',
  WITHDRAWN:             '#e879f9',
  SUSPENDED:             '#f97316',
  UNKNOWN:               '#d1d5db',
}
const STATUS_LABEL: Record<string, string> = {
  RECRUITING:            'Recruiting',
  COMPLETED:             'Completed',
  ACTIVE_NOT_RECRUITING: 'Active',
  NOT_YET_RECRUITING:    'Not yet',
  TERMINATED:            'Terminated',
  WITHDRAWN:             'Withdrawn',
  SUSPENDED:             'Suspended',
  UNKNOWN:               'Unknown',
}
function StatusDonut({ rows }: { rows: { status: string; trial_count: number }[] }) {
  if (!rows.length) return null
  const data = rows.map(r => ({
    name: STATUS_LABEL[r.status] ?? r.status,
    value: r.trial_count,
    fill: STATUS_COLORS[r.status] ?? '#d1d5db',
  }))
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
      <PieChart width={140} height={140}>
        <Pie data={data} cx={65} cy={65} innerRadius={34} outerRadius={56}
          paddingAngle={2} dataKey="value">
          {data.map((d, i) => <Cell key={i} fill={d.fill} />)}
        </Pie>
        <ReTooltip
          contentStyle={{ border: '1px solid var(--border)', borderRadius: 8, fontSize: 11 }}
          formatter={(v) => [Number(v ?? 0).toLocaleString(), '']}
        />
      </PieChart>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
        {data.map(d => (
          <div key={d.name} style={{ display: 'flex', alignItems: 'center', gap: 5, fontSize: 11, color: 'var(--text-2)' }}>
            <span style={{ width: 8, height: 8, borderRadius: '50%', background: d.fill, flexShrink: 0, display: 'inline-block' }} />
            <span>{d.name}</span>
            <span style={{ marginLeft: 'auto', fontWeight: 600, color: 'var(--text-1)', paddingLeft: 8 }}>{d.value.toLocaleString()}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

/* ── Conditions bar ────────────────────────────────── */
function ConditionsBar({ rows }: { rows: { condition: string; trial_count: number }[] }) {
  if (!rows.length) return null
  const max = Math.max(...rows.map(r => r.trial_count), 1)
  const short = (s: string) => s.length > 34 ? s.slice(0, 32) + '…' : s
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      {rows.map(r => (
        <div key={r.condition} className="sponsor-row">
          <div className="sponsor-name" title={r.condition} style={{ flex: '0 0 190px', fontSize: 11 }}>
            {short(r.condition)}
          </div>
          <div className="sponsor-bar-track">
            <div className="sponsor-bar-fill" style={{ width: `${(r.trial_count / max) * 100}%` }} />
          </div>
          <div className="sponsor-count">{r.trial_count}</div>
        </div>
      ))}
    </div>
  )
}

/* ── Phase trend line chart (from readouts data) ────── */
const PHASE_LINES = [
  { key: 'phase1', label: 'Phase 1', color: '#fbbf24' },
  { key: 'phase2', label: 'Phase 2', color: '#f97316' },
  { key: 'phase3', label: 'Phase 3', color: '#dc2626' },
  { key: 'phase4', label: 'Phase 4', color: '#7c3aed' },
] as const

function PhaseTrendChart({ rows }: { rows: ReadoutRow[] }) {
  const currentYear = new Date().getFullYear()
  if (!rows.length) return null
  // Only lines with data somewhere
  const lines = PHASE_LINES.filter(l => rows.some(r => (r as unknown as Record<string, number>)[l.key] > 0))
  if (!lines.length) return null
  return (
    <ResponsiveContainer width="100%" height={200}>
      <LineChart data={rows} margin={{ top: 4, right: 8, bottom: 0, left: -18 }}>
        <XAxis dataKey="year" tick={{ fontSize: 10, fill: 'var(--text-4)' }} axisLine={false} tickLine={false} interval="preserveStartEnd" />
        <YAxis tick={{ fontSize: 10, fill: 'var(--text-4)' }} axisLine={false} tickLine={false} width={28} />
        <RTooltip contentStyle={{ border: '1px solid var(--border)', borderRadius: 8, fontSize: 11 }} />
        <Legend wrapperStyle={{ fontSize: 10 }} iconSize={8} verticalAlign="bottom" align="center" />
        <ReferenceLine x={currentYear} stroke="var(--text-4)" strokeDasharray="3 3" strokeWidth={1} />
        {lines.map(l => (
          <Line key={l.key} type="monotone" dataKey={l.key} name={l.label}
            stroke={l.color} strokeWidth={2} dot={false} activeDot={{ r: 3 }} />
        ))}
      </LineChart>
    </ResponsiveContainer>
  )
}

/* ── Drug class bar (mechanism breakdown) ──────────── */
function DrugClassBar({ rows }: { rows: { class: string; drug_count: number; trial_count: number }[] }) {
  if (!rows.length) return null
  const max = Math.max(...rows.map(r => r.trial_count), 1)
  const short = (s: string) => s.length > 30 ? s.slice(0, 28) + '…' : s
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      {rows.map(r => (
        <div key={r.class} className="sponsor-row" title={`${r.drug_count} drugs · ${r.trial_count} trials`}>
          <div className="sponsor-name" style={{ flex: '0 0 160px', fontSize: 11 }}>
            {short(r.class)}
          </div>
          <div className="sponsor-bar-track">
            <div className="sponsor-bar-fill" style={{ width: `${(r.trial_count / max) * 100}%` }} />
          </div>
          <div className="sponsor-count">{r.trial_count}</div>
        </div>
      ))}
    </div>
  )
}

type NavTab  = 'Trials' | 'Drugs' | 'Targets' | 'Sponsors' | 'CGT'
type ViewTab = 'Landscape' | 'Trials' | 'Readouts'

// What each nav tab's search bar label and placeholder say
const NAV_META: Record<NavTab, { label: string; placeholder: string }> = {
  Targets:  { label: 'Target',  placeholder: 'e.g. GLP1R, semaglutide…' },
  Trials:   { label: 'Search',  placeholder: 'Trial title or NCT ID…' },
  Drugs:    { label: 'Drug',    placeholder: 'e.g. Tirzepatide, Liraglutide…' },
  Sponsors: { label: 'Sponsor', placeholder: 'e.g. Novo Nordisk, Eli Lilly…' },
  CGT:      { label: 'Modality', placeholder: 'e.g. CAR-T, AAV, siRNA…' },
}

export default function App() {
  // Sync navTab with URL hash: #Targets, #Targets/PDCD1, #CGT/CAR-T …
  const rawHash = window.location.hash.slice(1)
  const [hashTab, hashQuery, hashView] = rawHash.split('/')
  const [navTab,  setNavTab]  = useState<NavTab>(
    ['Trials','Drugs','Targets','Sponsors','CGT'].includes(hashTab) ? (hashTab as NavTab) : 'Targets'
  )
  const [viewTab, setViewTab] = useState<ViewTab>(
    ['Landscape','Trials','Readouts'].includes(hashView) ? (hashView as ViewTab) : 'Landscape'
  )

  // Pre-load a query from the hash (e.g. #Targets/PDCD1 or #Targets/PDCD1/Readouts)
  useEffect(() => {
    if (hashQuery && ['Targets','Drugs','Sponsors'].includes(hashTab)) {
      setQueries(prev => ({ ...prev, [hashTab]: hashQuery }))
      setInputs(prev  => ({ ...prev,  [hashTab]: hashQuery }))
    }
  }, []) // eslint-disable-line

  const switchTab = (t: NavTab) => {
    setNavTab(t)
    window.location.hash = t
  }

  // per-tab search inputs & committed queries
  const [inputs,  setInputs]  = useState<Record<NavTab, string>>({ Targets: '', Trials: '', Drugs: '', Sponsors: '', CGT: '' })
  const [queries, setQueries] = useState<Record<NavTab, string>>({ Targets: '', Trials: '', Drugs: '', Sponsors: '', CGT: '' })

  const input = inputs[navTab]
  const query = queries[navTab]

  const setInput = (v: string) => setInputs(prev => ({ ...prev, [navTab]: v }))
  const commit   = (v: string) => {
    const val = v.trim()
    if (!val) return
    // For Targets tab: resolve alias → canonical gene symbol before committing
    const resolved = navTab === 'Targets' ? resolveTargetAlias(val) : val
    setInputs(prev  => ({ ...prev,  [navTab]: resolved }))
    setQueries(prev => ({ ...prev, [navTab]: resolved }))
    // Trials tab goes straight to results — no landscape step
    if (navTab !== 'Trials') setViewTab('Landscape')
  }
  const clear = () => {
    setInputs(prev  => ({ ...prev,  [navTab]: '' }))
    setQueries(prev => ({ ...prev, [navTab]: '' }))
  }

  // Landscape data — keyed on "Targets" topic query only
  const targetQuery = queries['Targets']
  const [landscape,   setLandscape]   = useState<LandscapeRow[]>([])
  const [sponsors,    setSponsors]    = useState<SponsorRow[]>([])
  const [readouts,    setReadouts]    = useState<ReadoutRow[]>([])
  const [regions,     setRegions]     = useState<RegionRow[]>([])
  const [statusData,  setStatusData]  = useState<{ status: string; trial_count: number }[]>([])
  const [conditions,  setConditions]  = useState<{ condition: string; trial_count: number }[]>([])
  const [drugClasses, setDrugClasses] = useState<{ class: string; drug_count: number; trial_count: number }[]>([])
  const [lsLoading, setLsLoading] = useState(false)

  useEffect(() => {
    if (!targetQuery) return
    setLsLoading(true)
    Promise.all([
      fetchLandscape({ target: targetQuery, limit: 20 }),
      fetchSponsors({ target: targetQuery, limit: 10 }),
      fetchReadouts({ target: targetQuery }),
      fetchRegions({ target: targetQuery, limit: 12 }),
      fetchStatus({ target: targetQuery }),
      fetchConditions({ target: targetQuery, limit: 12 }),
      fetchDrugClasses(targetQuery),
    ]).then(([l, s, r, rg, st, cond, dc]) => {
      setLandscape(l); setSponsors(s); setReadouts(r); setRegions(rg)
      setStatusData(st); setConditions(cond); setDrugClasses(dc)
      setLsLoading(false)
    })
  }, [targetQuery])

  // Sponsors tab query only — SponsorsDetailPage fetches its own data
  const sponsorQuery = queries['Sponsors']

  // Targets listing (preload for cache)
  const [allTargets, setAllTargets] = useState<import('./api').TargetSummary[]>([])
  useEffect(() => { fetchTargets().then(t => setAllTargets(t)) }, [])

  // Resolve alias → gene symbol when user searches on Targets tab
  // e.g. "BCMA" → "TNFRSF17", "PD-1" → "PDCD1", "HER2" → "ERBB2"
  const resolveTargetAlias = (raw: string): string => {
    if (!allTargets.length) return raw
    const q = raw.trim().toLowerCase()
    // 1. Exact gene symbol match
    const exact = allTargets.find(t => t.topic.toLowerCase() === q)
    if (exact) return exact.topic
    // 2. Alias match
    const byAlias = allTargets.find(t =>
      (t.aliases || []).some(a => a.toLowerCase() === q)
    )
    if (byAlias) return byAlias.topic
    // 3. No match — return as-is (backend will just find nothing, that's ok)
    return raw.trim()
  }

  const selectTarget = (topic: string) => {
    setInputs(prev  => ({ ...prev,  Targets: topic }))
    setQueries(prev => ({ ...prev, Targets: topic }))
    switchTab('Targets')
    setViewTab('Landscape')
  }

  const topDrug    = landscape[0]?.drug ?? '—'
  const topPh3     = landscape.find(r => r.drug === topDrug)?.phase3 ?? 0
  const peakYear   = readouts.reduce<ReadoutRow | null>((b, r) => r.count > (b?.count ?? 0) ? r : b, null)
  const totalCount = landscape.reduce((s, r) => s + r.total, 0)

  // Sponsors tab landing — select via query commit
  const selectSponsor = (name: string) => {
    setInputs(prev   => ({ ...prev, Sponsors: name }))
    setQueries(prev  => ({ ...prev, Sponsors: name }))
  }

  const { label, placeholder } = NAV_META[navTab]

  return (
    <div className="app">

      {/* ── Top navigation ───────────────────────────── */}
      <nav className="nav">
        <span className="nav-brand">TrialBrowser</span>
        <div className="nav-tabs">
          {(['Trials', 'Drugs', 'Targets', 'Sponsors', 'CGT'] as NavTab[]).map(t => (
            <button key={t} className={`nav-tab ${navTab === t ? 'active' : ''}`}
              onClick={() => switchTab(t)}>{t}</button>
          ))}
        </div>
      </nav>

      {/* ── Context / search bar ────────────────────── */}
      <div className="target-bar">
        <span className="target-label">{label}</span>
        {query ? (
          <>
            <span className="target-chip">{query}<button onClick={clear}>×</button></span>
            <div className="search-input-wrap" style={{ marginLeft: 8 }}>
              <input value={input} onChange={e => setInput(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && commit(input)}
                placeholder={`Search another ${label.toLowerCase()}…`} />
            </div>
          </>
        ) : (
          <div className="search-input-wrap">
            <input value={input} onChange={e => setInput(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && commit(input)}
              placeholder={placeholder} />
            <button className="btn-primary" onClick={() => commit(input)}>Search</button>
          </div>
        )}
        {lsLoading && (
          <span style={{ fontSize: 12, color: 'var(--text-4)', marginLeft: 8 }}>Loading…</span>
        )}
        <span className="search-hint" style={{ marginLeft: 'auto' }}>
          Edit the search above · add words like phase 3, recruiting, or a country to narrow it
        </span>
      </div>

      {/* ══════════════════════════════════════════════
          TARGETS TAB
      ══════════════════════════════════════════════ */}
      {navTab === 'Targets' && !targetQuery && (
        <TargetsPage onSelect={selectTarget} type="target" />
      )}

      {navTab === 'Targets' && targetQuery && (
        <LandscapeSection
          query={targetQuery} loading={lsLoading} target={targetQuery}
          landscape={landscape} sponsors={sponsors} readouts={readouts} regions={regions}
          statusData={statusData} conditions={conditions} drugClasses={drugClasses}
          totalCount={totalCount} topDrug={topDrug} topPh3={topPh3} peakYear={peakYear}
          viewTab={viewTab} setViewTab={setViewTab}
          onDrugClick={(drug) => {
            setInputs(prev => ({ ...prev, Drugs: drug }))
            setQueries(prev => ({ ...prev, Drugs: drug }))
            switchTab('Drugs')
          }}
        />
      )}

      {/* ══════════════════════════════════════════════
          DRUGS TAB — search by drug name, show landscape filtered to that drug
      ══════════════════════════════════════════════ */}
      {navTab === 'Drugs' && !query && (
        <DrugsPage onSelect={(drug) => {
          setInputs(prev  => ({ ...prev,  Drugs: drug }))
          setQueries(prev => ({ ...prev, Drugs: drug }))
          setViewTab('Landscape')
        }} />
      )}
      {navTab === 'Drugs' && query && (
        <DrugDetailPage drug={query} />
      )}

      {/* ══════════════════════════════════════════════
          TRIALS TAB — full-text search goes straight to trial list
      ══════════════════════════════════════════════ */}
      {navTab === 'Trials' && !query && (
        <EmptyState icon="🔬" title="Search trials" sub="Enter a keyword, drug name, or condition to browse matching trials." />
      )}
      {navTab === 'Trials' && query && (
        <div style={{ padding: '24px 28px' }}>
          <div className="card">
            <div className="card-title" style={{ marginBottom: 16 }}>
              Trials matching <span style={{ color: 'var(--indigo)' }}>"{query}"</span>
            </div>
            {/* Pass query as freetext search, use GLP1R as topic if we have it, else use query itself */}
            <TrialsList target={targetQuery || undefined} search={query} />
          </div>
        </div>
      )}

      {/* ══════════════════════════════════════════════
          SPONSORS TAB — search by sponsor, show their trial breakdown
      ══════════════════════════════════════════════ */}
      {navTab === 'Sponsors' && !sponsorQuery && (
        <SponsorsPage onSelect={selectSponsor} />
      )}
      {navTab === 'Sponsors' && sponsorQuery && (
        <SponsorsDetailPage name={sponsorQuery} />
      )}

      {/* ══════════════════════════════════════════════
          CGT TAB — cell & gene therapy by modality
      ══════════════════════════════════════════════ */}
      {navTab === 'CGT' && (
        <CgtPage initialModality={queries['CGT'] || undefined} />
      )}

    </div>
  )
}

/* ── Shared landscape section ──────────────────────── */
function LandscapeSection({ query, target, drug, loading, landscape, sponsors, readouts, regions,
  statusData, conditions, drugClasses, totalCount, topDrug, topPh3, peakYear, viewTab, setViewTab, onDrugClick }:
{
  query: string; target?: string; drug?: string; loading: boolean
  landscape: LandscapeRow[]; sponsors: SponsorRow[]; readouts: ReadoutRow[]; regions: RegionRow[]
  statusData: { status: string; trial_count: number }[]
  conditions: { condition: string; trial_count: number }[]
  drugClasses: { class: string; drug_count: number; trial_count: number }[]
  totalCount: number; topDrug: string; topPh3: number; peakYear: ReadoutRow | null
  viewTab: ViewTab; setViewTab: (v: ViewTab) => void
  onDrugClick?: (drug: string) => void
}) {
  return (
    <>
      <div className="page-heading">
        {loading
          ? <div className="skeleton" style={{ height: 28, width: 360 }} />
          : <>
              <h1>{totalCount.toLocaleString()} ongoing and finished trials</h1>
              {topDrug !== '—' && peakYear && (
                <p>{topDrug} leads phase 3 with {topPh3} trials. Phase 3 completions peak in {peakYear.year} ({peakYear.count}).</p>
              )}
            </>
        }
      </div>
      <div className="view-tabs">
        {(['Landscape', 'Trials', 'Readouts'] as ViewTab[]).map(v => (
          <button key={v} className={`view-tab ${viewTab === v ? 'active' : ''}`}
            onClick={() => setViewTab(v)}>{v}</button>
        ))}
      </div>

      {/* ── Landscape tab ─────────────────────── */}
      {viewTab === 'Landscape' && (
        <div className="main">
          <div className="left-col">
            <div className="card">
              <div className="card-title">Drugs by phase</div>
              <div className="card-subtitle">Showing {landscape.length} drugs · sorted by total trials</div>
              {loading
                ? <div className="skeleton" style={{ height: 200 }} />
                : landscape.length > 0
                  ? <LandscapeTable rows={landscape} onDrugClick={onDrugClick} />
                  : <p style={{ color: 'var(--text-4)', fontSize: 13 }}>No data for "{query}"</p>
              }
            </div>
          </div>
          <div className="right-col">
            <div className="card">
              <div className="card-title">Primary completion timeline</div>
              <div className="card-subtitle">{readouts.length} years with data</div>
              {loading ? <div className="skeleton" style={{ height: 180 }} /> : <ReadoutChart rows={readouts} />}
            </div>
            {/* Sponsor + Region side by side */}
            <div style={{ display: 'flex', gap: 14 }}>
              <div className="card" style={{ flex: 1, minWidth: 0 }}>
                <div className="card-title">Top sponsors</div>
                <div className="card-subtitle">By trial count</div>
                {loading ? <div className="skeleton" style={{ height: 140 }} /> : <SponsorChart data={sponsors} />}
              </div>
              {(loading || regions.length > 0) && (
                <div className="card" style={{ flex: 1, minWidth: 0 }}>
                  <div className="card-title">Sites by country</div>
                  <div className="card-subtitle">Top {regions.length}</div>
                  {loading ? <div className="skeleton" style={{ height: 140 }} /> : <RegionChart rows={regions} />}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* ── Trials tab ────────────────────────── */}
      {viewTab === 'Trials' && (
        <div style={{ padding: '24px 28px' }}>
          <div className="card">
            <TrialsList target={target} drug={drug} />
          </div>
        </div>
      )}

      {/* ── Readouts tab — horizontal chart grid ─ */}
      {viewTab === 'Readouts' && (
        <div style={{ padding: '24px 28px', display: 'flex', flexDirection: 'column', gap: 20 }}>

          {/* Row 1: timeline (60%) + status donut (40%) */}
          <div style={{ display: 'flex', gap: 20 }}>
            <div className="card" style={{ flex: '3 1 0', minWidth: 0 }}>
              <div className="card-title">Primary completion timeline</div>
              <div className="card-subtitle">All phases · {readouts.length} years with data</div>
              {loading
                ? <div className="skeleton" style={{ height: 200 }} />
                : <ReadoutChart rows={readouts} />
              }
            </div>
            <div className="card" style={{ flex: '2 1 0', minWidth: 0 }}>
              <div className="card-title">Trial status</div>
              <div className="card-subtitle">
                {statusData.find(s => s.status === 'RECRUITING')
                  ? <span style={{ color: '#16a34a' }}>
                      {statusData.find(s => s.status === 'RECRUITING')!.trial_count.toLocaleString()} recruiting
                    </span>
                  : 'Status breakdown'}
              </div>
              {loading
                ? <div className="skeleton" style={{ height: 180 }} />
                : <StatusDonut rows={statusData} />
              }
            </div>
          </div>

          {/* Row 2: phase trend (60%) + drug class breakdown (40%) */}
          <div style={{ display: 'flex', gap: 20 }}>
            <div className="card" style={{ flex: '3 1 0', minWidth: 0 }}>
              <div className="card-title">Phase trend over time</div>
              <div className="card-subtitle">Completions per phase per year</div>
              {loading
                ? <div className="skeleton" style={{ height: 200 }} />
                : <PhaseTrendChart rows={readouts} />
              }
            </div>
            <div className="card" style={{ flex: '2 1 0', minWidth: 0 }}>
              <div className="card-title">Drug class breakdown</div>
              <div className="card-subtitle">By mechanism · trials</div>
              {loading
                ? <div className="skeleton" style={{ height: 200 }} />
                : <DrugClassBar rows={drugClasses} />
              }
            </div>
          </div>

          {/* Row 3: top indications (50%) + regions (50%) */}
          <div style={{ display: 'flex', gap: 20 }}>
            <div className="card" style={{ flex: 1, minWidth: 0 }}>
              <div className="card-title">Top indications</div>
              <div className="card-subtitle">{conditions.length} conditions</div>
              {loading
                ? <div className="skeleton" style={{ height: 200 }} />
                : <ConditionsBar rows={conditions} />
              }
            </div>
            <div className="card" style={{ flex: 1, minWidth: 0 }}>
              <div className="card-title">Trial sites by country</div>
              <div className="card-subtitle">Top {regions.length} countries</div>
              {loading
                ? <div className="skeleton" style={{ height: 200 }} />
                : <RegionChart rows={regions} />
              }
            </div>
          </div>

          {/* Row 3: sponsors */}
          <div className="card">
            <div className="card-title">Top sponsors</div>
            <div className="card-subtitle">By trial count</div>
            {loading
              ? <div className="skeleton" style={{ height: 140 }} />
              : <SponsorChart data={sponsors} />
            }
          </div>

        </div>
      )}
    </>
  )
}

/* ── Empty state ───────────────────────────────────── */
function EmptyState({ icon, title, sub }: { icon: string; title: string; sub: string }) {
  return (
    <div style={{ padding: '64px 28px', textAlign: 'center' }}>
      <div style={{ fontSize: 36, marginBottom: 12 }}>{icon}</div>
      <p style={{ fontSize: 16, fontWeight: 600, color: 'var(--text-2)', marginBottom: 6 }}>{title}</p>
      <p style={{ fontSize: 13, color: 'var(--text-4)', maxWidth: 360, margin: '0 auto' }}>{sub}</p>
    </div>
  )
}
