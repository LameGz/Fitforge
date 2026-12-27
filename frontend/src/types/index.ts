/* ──────────────────────────────────────────────────────────────
 * Style Commander · shared domain types
 * Mirrors app/server.py + app/rule_engine.py payloads (tolerant to extras).
 * ────────────────────────────────────────────────────────────── */

export type Group = 'top' | 'outerwear' | 'bottom' | 'one_piece' | 'shoes' | 'bag' | 'accessory'
export type LayerRole =
  | 'top'
  | 'mid_layer'
  | 'outerwear'
  | 'bottom'
  | 'one_piece'
  | 'shoes'
  | 'bag'
  | 'accessory'
export type Fit = 'skinny' | 'slim' | 'regular' | 'relaxed' | 'oversized'
export type CategoryKey = 'all' | 'outer' | 'knit' | 'shirt' | 'base' | 'bottom' | 'shoes' | 'acc'
export type Priority = 'S+' | 'S' | 'A+' | 'A' | string

export interface Swatch {
  name: string
  hex: string
  ratio?: number
  lab?: number[]
  lightness_tier?: 'low' | 'mid' | 'high' | string
  saturation_tier?: string
  is_neutral?: boolean
}

export interface WishlistMeta {
  priority?: Priority
  batch?: number
  target_specs?: string[]
  unlocks_reason?: string
  avoid_pitfalls?: string[]
  recommended_pair_ids?: string[]
}

export interface Item {
  id: string
  name: string
  is_wishlist?: boolean
  category: { group: Group | string; type: string; subtype?: string | null }
  construction?: Record<string, string | number | boolean | null | undefined>
  fabric?: {
    visual_material?: string[]
    texture?: string
    sheen?: string
    structure?: number
    thermal_level?: number
    [k: string]: unknown
  }
  appearance?: { palette?: Swatch[]; semantic_color?: string; pattern?: string; [k: string]: unknown }
  styling?: {
    layer_role?: LayerRole | string
    allowed_roles?: string[]
    styles?: string[]
    occasions?: string[]
    seasons?: string[]
    formality?: number
    [k: string]: unknown
  }
  personal_fit?: { size_label?: string; notes?: string }
  assets: { original?: string; cutout: string; thumbnail?: string; cutout_mode?: string; [k: string]: unknown }
  inventory?: { status?: string; wear_count?: number; favorite?: boolean; [k: string]: unknown }
  provenance?: { updated_at?: string; needs_review?: boolean; model?: string; [k: string]: unknown }
  wishlist_meta?: WishlistMeta
}

export interface Placement {
  item_id: string
  role?: string
  x: number
  y: number
  scale: number
  rotation: number
  z: number
}

export interface WeatherTier {
  temp_c: number
  tier: string
  label: string
  is_rainy: boolean
  is_windy: boolean
  advice: string
}

export interface Weather {
  city: string
  temp_c: number
  feels_like_c: number
  temp_min_c: number
  temp_max_c: number
  rain_prob: number
  wind_kmh: number
  condition_zh: string
  is_rainy: boolean
  is_windy: boolean
  tier_info?: WeatherTier | null
  updated_at?: string
}

export interface Finding {
  rule_id: string
  status: 'pass' | 'tip' | 'warn' | string
  title: string
  detail: string
  action?: string
  consensus?: string
  source_videos?: unknown[]
}

export interface WishDeltaItem {
  id: string
  name: string
  priority?: Priority
  target_specs: string[]
  unlocks_reason: string
}

export interface Evaluation {
  version: string
  score: number
  scores: { wearability: number; cohesion: number; physique_edge: number }
  weather_tier?: WeatherTier | null
  color_breakdown: Swatch[]
  findings: Finding[]
  summary: string
  styling_notes: string[]
  wishlist_delta?: { wishlist_items: WishDeltaItem[]; summary: string } | null
}

export type RouteTier = 'safe' | 'physique' | 'contrast' | 'wishlist_delta' | string

export interface Recommendation {
  tier: RouteTier
  title: string
  subtitle: string
  items: Placement[]
  item_ids: string[]
  wishlist_ids: string[]
  score: number
  scores: Evaluation['scores']
  styling_notes: string[]
  evaluation: Evaluation
}

export interface Outfit {
  id: string
  title: string
  occasion?: string
  canvas?: { aspect_ratio?: string; background?: string }
  items: Placement[]
  rule_version?: string
  feedback?: unknown
  created_at?: string
}

export interface Health {
  ok: boolean
  knowledge_version?: string
  rules_count?: number
  wardrobe_count?: number
  wishlist_count?: number
  lan_urls?: string[]
  llm_ready?: { chat?: boolean; vision?: boolean; tryon?: boolean }
  rembg_installed?: boolean
}

export interface Profile {
  city?: string
  height_cm?: number | null
  weight_kg?: number | null
  shoulder_cm?: number | null
  chest_cm?: number | null
  waist_cm?: number | null
  hip_cm?: number | null
  inseam_cm?: number | null
  thigh_cm?: number | null
  shoulder_type?: string
  torso_leg_ratio?: string
  thigh_build?: string
  belly_note?: string
  skin_tone?: string
  undertone?: string
  contrast?: string
  face_lines?: string
  body_notes?: string
  preferred_near_face_colors?: string[]
  dislikes?: string[]
  photos?: { full_body?: string | null; face_portrait?: string | null }
  updated_at?: string | null
  [k: string]: unknown
}

export interface ProfileAnalysis {
  metrics: Record<string, number>
  traits: string[]
  directives: { dim: string; rule: string }[]
  has_measurements: boolean
  filled_score: number
}

/* ─────────── LLM / 国模 ─────────── */
export type LlmSlot = 'chat' | 'vision' | 'tryon'

export interface LlmProvider {
  id: string
  name: string
  slots: LlmSlot[]
  base_url: string
  /** union of chat + vision models (legacy / fallback) */
  models: string[]
  chat_models?: string[]
  vision_models?: string[]
  supports_vision?: boolean
  allow_empty_key?: boolean
  note?: string
  default_model?: string
  docs_url?: string
  key_hint?: string
}

export interface LlmSlotConfig {
  provider?: string
  base_url?: string
  model?: string
  has_api_key?: boolean
  api_key_masked?: string
  enabled?: boolean
}

export interface LlmConfigState {
  chat: LlmSlotConfig
  vision: LlmSlotConfig
  tryon: LlmSlotConfig
  has_external_api_key?: boolean
  external_api_key_enabled?: boolean
  external_api_key_masked?: string
}

export interface LlmTestResult {
  ok: boolean
  latency_ms?: number
  reply?: string
  model?: string
  error?: string
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant' | 'system'
  content: string
  recommended_item_ids?: string[]
  canvas_items?: Placement[]
  evaluation?: Evaluation | null
  wear_notes?: string[]
  look_title?: string
  meta?: { provider?: string; model?: string; latency_ms?: number }
  pending?: boolean
  error?: boolean
}

export interface OpenApiGuide {
  local_url: string
  lan_urls: string[]
  docs_url: string
  token_enabled: boolean
  token_hint?: string
  endpoints: { method: string; path: string; desc: string }[]
  examples: { curl: string; python: string; node: string }
}

export interface UploadOptions {
  group: Group
  layer_role: LayerRole
  fit: Fit
  cutout_mode: 'auto' | 'rembg' | 'border' | 'none' | string
  auto_tag_with_vlm: boolean
}
