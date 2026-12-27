/* ──────────────────────────────────────────────────────────────
 * Fitforge v2.0.0 · frozen contract types
 * Mirrors docs/contracts/v2-api-and-schema.md (tolerant to extras).
 * ────────────────────────────────────────────────────────────── */
import type { Item, Placement, Swatch } from './index'

/* ─────────── session & owner guard ─────────── */
export type SessionMode = 'private' | 'public_demo'

export interface SessionInfo {
  mode: SessionMode
  public_demo_only: boolean
  owner_pin_configured: boolean
  owner_unlocked: boolean
  app_name: string
  version: string
}

/* ─────────── visual critic ─────────── */
export type CritiqueMode = 'vlm' | 'offline' | 'demo_precomputed' | string
export type DimKey = 'silhouette' | 'color' | 'layering' | 'texture' | 'context'
export type Grade = 'S' | 'A' | 'B' | 'C' | string
export type FatalCode = 'C1' | 'C2' | 'C3' | 'C4' | 'C5' | string

export interface CritiqueDim {
  label: string
  score: number
  note: string
}

export interface CritiqueFatal {
  code: FatalCode
  severity: number
  /** normalised [x, y, w, h] on the 3:4 collage */
  bbox: [number, number, number, number]
  region: string
  seen: string
  why: string
  rule_ids: string[]
}

export type FixAction = 'swap' | 'tuck' | 'open' | 'roll' | 'add' | 'remove' | string

export interface CritiqueFix {
  action: FixAction
  target_item_id: string | null
  replacement_item_id: string | null
  instruction: string
  expected_delta: number
}

export interface CritiqueAfter {
  item_ids: string[]
  items: Item[]
  placements?: Placement[]
  overall: number
  grade: Grade
  dims: Partial<Record<DimKey, CritiqueDim>>
  headline: string
}

export interface ColorRatio {
  base: Swatch[]
  bridge: Swatch[]
  accent: Swatch[]
  temp?: string
}

export interface CritiqueReference {
  card_id: string
  title: string
  image: string
  license?: string
  matched_on: string[]
  comparison_note: string
}

export interface CritiqueResult {
  version: string
  critique_id: string
  mode: CritiqueMode
  evidence_level: 'flatlay' | 'try_on' | 'metadata_only' | string
  asset_quality: 'real_photos' | 'mixed_assets' | 'demo_illustrations' | string
  archetype_id?: string
  overall: number
  grade: Grade
  headline: string
  dims: Record<DimKey, CritiqueDim>
  fatal: CritiqueFatal[]
  one_fix: CritiqueFix | null
  after: CritiqueAfter | null
  color_ratio: ColorRatio | null
  anchors: Record<string, string>
  references: CritiqueReference[]
  collage_url?: string | null
  wear_actions: string[]
  evidence: { observed: string[]; inferred: string[] }
  legacy_scores?: Record<string, number>
  /** client-side additions (never sent by backend) */
  item_ids?: string[]
  placements?: Placement[]
  items?: Item[]
  created_at?: string
  /** honest note when the frontend had to compute locally */
  local_note?: string
}

export interface FixOption {
  one_fix: CritiqueFix
  after: CritiqueAfter | null
  delta: number
  rationale?: string
}

/* ─────────── public demo sandbox ─────────── */
export type ArchetypeId = 'broad_athletic' | 'slim_clean' | 'retro_stocky' | string

export interface DemoLook {
  look_id: string
  title: string
  item_ids: string[]
  placements?: Placement[]
  critique?: CritiqueResult | null
}

export interface StyleCardLite {
  title: string
  desc: string
}

export interface DemoArchetype {
  archetype_id: ArchetypeId
  label: string
  height_cm: number
  weight_kg: number
  tagline: string
  summary: string
  palette: Swatch[]
  style_cards: StyleCardLite[]
  items: Item[]
  looks: DemoLook[]
  featured_critique: CritiqueResult | null
}

export type BuildKey = 'inverted' | 'h_slim' | 'o_stocky'
export type ContrastKey = 'high' | 'medium' | 'low'

export interface OnboardingInput {
  build: BuildKey
  height_cm: number
  weight_kg: number
  contrast: ContrastKey
  styles: string[]
}

export interface StyleCard {
  archetype_id: ArchetypeId
  style_title: string
  subtitle?: string
  palette: Swatch[]
  formulas: string[]
  dos: string[]
  donts: string[]
  reference_diagram_url?: string | null
  featured_critique?: CritiqueResult | null
  local?: boolean
}

/* ─────────── daily loop ─────────── */
export interface CheckinInput {
  date?: string
  outfit_id?: string
  title?: string
  item_ids: string[]
  weather?: unknown
  occasion?: string
  rating: number
  would_repeat: boolean
  notes?: string
}

export interface CheckinEvent {
  id: string
  date: string
  title?: string
  item_ids: string[]
  rating: number
  would_repeat: boolean
  notes?: string
}

export interface SignatureFormula {
  formula_id: string
  title: string
  item_ids: string[]
  wears: number
  required: number
  promoted: boolean
  avg_rating?: number
  last_worn?: string
}

export interface LaundryEntry {
  item_id: string
  name?: string
  status: 'laundry' | 'needs_wash' | string
  wears_since_wash?: number
}

export interface DailyCalendar {
  month: string
  events: CheckinEvent[]
  streak_days: number
  laundry_items: LaundryEntry[]
  formulas: SignatureFormula[]
}

/* ─────────── muse bundle ─────────── */
export interface MuseManifestSummary {
  ready: boolean
  cards: number
  images: number
  size_bytes: number | null
  built_at: string | null
  version: string | null
  raw: Record<string, unknown>
}

export interface MuseStatus {
  public_ready: boolean
  private_ready: boolean
  public_manifest: MuseManifestSummary
  private_manifest: MuseManifestSummary
  download_urls: { public: string; private: string }
}
