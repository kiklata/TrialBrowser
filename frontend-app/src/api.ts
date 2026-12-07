import type { LandscapeRow, SponsorRow, ReadoutRow, RegionRow, TrialsResponse, CgtStat, CgtTargetRow, CgtTrial } from './types'

export type { ReadoutRow, RegionRow }

export interface TargetSummary {
  topic: string
  full_name: string
  family: string | null
  subunit_count: number | null
  member_genes: string[] | null
  aliases: string[] | null
  drug_count: number
  trial_count: number
  phase3_count: number
  recruiting_count: number
  top_drug: string | null
}

export interface DrugSummary {
  name: string
  chembl_id: string
  mechanism: string
  targets: string[]
  trial_count: number
  phase3_count: number
  recruiting_count: number
  top_sponsor: string | null
}

export interface SponsorSearchResult {
  sponsor: string
  trial_count: number
  phase3_count: number
  recruiting_count: number
  drugs: string[] | null
  targets: string[] | null
}

// ── Helpers ─────────────────────────────────────────────
const qs = (p: Record<string, string | number | undefined>) =>
  Object.entries(p)
    .filter(([, v]) => v !== undefined && v !== '')
    .map(([k, v]) => `${k}=${encodeURIComponent(v!)}`)
    .join('&')

// ── Endpoints ───────────────────────────────────────────
export async function fetchTargets(): Promise<TargetSummary[]> {
  const r = await fetch('/api/targets')
  return r.json()
}

export async function fetchDrugs(): Promise<DrugSummary[]> {
  const r = await fetch('/api/drugs')
  return r.json()
}

export async function fetchLandscape(
  params: { target?: string; drug?: string; limit?: number }
): Promise<LandscapeRow[]> {
  const r = await fetch(`/api/landscape?${qs(params as Record<string, string>)}`)
  return r.json()
}

export async function fetchSponsors(
  params: { target?: string; drug?: string; phase?: string; limit?: number }
): Promise<SponsorRow[]> {
  const r = await fetch(`/api/sponsors?${qs(params as Record<string, string>)}`)
  return r.json()
}

export async function fetchReadouts(
  params: { target?: string; drug?: string; cgt_modality?: string; sponsor?: string; phase?: string }
): Promise<ReadoutRow[]> {
  const r = await fetch(`/api/readouts?${qs(params as Record<string, string>)}`)
  return r.json()
}

export async function fetchRegions(
  params: { target?: string; drug?: string; cgt_modality?: string; limit?: number }
): Promise<RegionRow[]> {
  const r = await fetch(`/api/regions?${qs(params as Record<string, string | number>)}`)
  return r.json()
}

export async function fetchStatus(
  params: { target?: string; drug?: string }
): Promise<{ status: string; trial_count: number }[]> {
  const r = await fetch(`/api/status?${qs(params)}`)
  return r.json()
}

export async function fetchConditions(
  params: { target?: string; drug?: string; limit?: number }
): Promise<{ condition: string; trial_count: number }[]> {
  const r = await fetch(`/api/conditions?${qs(params as Record<string, string | number>)}`)
  return r.json()
}

export async function fetchDrugClasses(
  target: string
): Promise<{ class: string; drug_count: number; trial_count: number }[]> {
  const r = await fetch(`/api/drug_classes?target=${encodeURIComponent(target)}`)
  return r.json()
}

export async function fetchTrials(
  params: {
    target?: string; drug?: string; sponsor?: string
    phase?: string; status?: string; search?: string
    page?: number; page_size?: number
    sort?: string; sort_dir?: string
  }
): Promise<TrialsResponse> {
  const r = await fetch(`/api/trials?${qs(params as Record<string, string | number>)}`)
  return r.json()
}

export interface SponsorDetail {
  sponsor: string
  target_count: number
  drug_count: number
  trial_count: number
  phase1: number
  phase2: number
  phase3: number
  phase4: number
  observational: number
  no_phase: number
  recruiting: number
  completed: number
  targets: string[]
  top_drugs: {
    name: string
    trial_count: number
    phase3_count: number
    targets: string[]
  }[]
  phase_breakdown: { phase: string; count: number }[]
}

export async function fetchTopSponsors(limit = 5): Promise<{ sponsor: string; trial_count: number; phase3_count: number; recruiting_count: number; drug_count: number }[]> {
  const r = await fetch(`/api/sponsors/top?limit=${limit}`)
  return r.json()
}

export async function fetchSponsorDetail(name: string): Promise<SponsorDetail[]> {
  const r = await fetch(`/api/sponsors/detail?name=${encodeURIComponent(name)}`)
  return r.json()
}

export async function searchSponsors(name: string, limit = 20): Promise<SponsorSearchResult[]> {
  const r = await fetch(`/api/sponsors/search?name=${encodeURIComponent(name)}&limit=${limit}`)
  return r.json()
}

// ── CGT ─────────────────────────────────────────────────
export async function fetchCgtStats(): Promise<CgtStat[]> {
  const r = await fetch('/api/cgt/stats')
  return r.json()
}

export async function fetchCgtTargets(modality: string): Promise<CgtTargetRow[]> {
  const r = await fetch(`/api/cgt/targets?modality=${encodeURIComponent(modality)}`)
  return r.json()
}

export async function fetchCgtTrials(params: {
  modality?: string; target?: string; search?: string
  phase?: string; status?: string; sponsor?: string
  page?: number; page_size?: number; sort?: string; sort_dir?: string
}): Promise<{ total: number; page: number; page_size: number; items: CgtTrial[] }> {
  const r = await fetch(`/api/cgt/trials?${qs(params as Record<string, string | number>)}`)
  return r.json()
}

export async function fetchCgtStatus(modality: string): Promise<{ status: string; trial_count: number }[]> {
  const r = await fetch(`/api/cgt/status?modality=${encodeURIComponent(modality)}`)
  return r.json()
}

export async function fetchCgtConditions(modality: string, limit = 15): Promise<{ condition: string; trial_count: number }[]> {
  const r = await fetch(`/api/cgt/conditions?modality=${encodeURIComponent(modality)}&limit=${limit}`)
  return r.json()
}

export async function fetchCgtSponsors(modality: string, limit = 10): Promise<{ sponsor: string; trial_count: number }[]> {
  const r = await fetch(`/api/cgt/sponsors?modality=${encodeURIComponent(modality)}&limit=${limit}`)
  return r.json()
}
