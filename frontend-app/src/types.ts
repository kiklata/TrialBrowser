// Shared API types

export interface LandscapeRow {
  drug: string
  phase1: number
  phase2: number
  phase3: number
  phase4: number
  no_phase: number
  observational: number
  total: number
}

export interface SponsorRow {
  sponsor: string
  trial_count: number
}

export interface ReadoutRow {
  year: number
  phase1: number
  phase2: number
  phase3: number
  phase4: number
  no_phase: number
  observational: number
  count: number
}

export interface RegionRow {
  country: string
  count: number
}

export interface Trial {
  nct_id: string
  title: string
  phase: string | null
  status: string | null
  lead_sponsor: string | null
  primary_completion_date: string | null
  enrollment: number | null
  drugs: string[]
  targets: string[]
}

export interface TrialsResponse {
  total: number
  page: number
  page_size: number
  items: Trial[]
}
