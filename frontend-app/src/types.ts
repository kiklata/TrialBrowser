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

export interface CgtStat {
  modality: string
  category: string
  cell_type: string | null
  trial_count: number
  phase3_count: number
  recruiting_count: number
  phase1_count: number
  phase2_count: number
  top_target: string | null
}

export interface CgtTargetRow {
  target_antigen: string
  trial_count: number
  phase3_count: number
  recruiting_count: number
}

export interface CgtTrial {
  nct_id: string
  title: string
  phase: string | null
  status: string | null
  lead_sponsor: string | null
  primary_completion_date: string | null
  enrollment: number | null
  drugs: string[]
  modality: string
  target_antigen: string | null
}

