/* ──────────────────────────────────────────────────────────────
 * Fitforge v2.0.0 endpoints (frozen contract §3)
 * ────────────────────────────────────────────────────────────── */
import type { Weather } from '@/types'
import type {
  CheckinInput,
  CritiqueResult,
  DailyCalendar,
  FixOption,
  MuseManifestSummary,
  MuseStatus,
  OnboardingInput,
  SessionInfo,
  SignatureFormula,
  StyleCard,
} from '@/types/v2'
import { json, request } from './client'
import { arr, n, normalizeCritique, normalizeFixOptions, rec, s, strs } from '@/utils/critique'

const enc = encodeURIComponent

/* ─────────── session ─────────── */
export const sessionApi = {
  async get(): Promise<SessionInfo> {
    const r = rec(await request<unknown>('/api/session'))
    return {
      mode: s(r.mode) === 'public_demo' ? 'public_demo' : 'private',
      public_demo_only: Boolean(r.public_demo_only),
      owner_pin_configured: Boolean(r.owner_pin_configured),
      owner_unlocked: Boolean(r.owner_unlocked),
      app_name: s(r.app_name, 'Fitforge'),
      version: s(r.version, '2.0.0'),
    }
  },
  unlock: (pin: string) =>
    request<{ ok: boolean; owner_unlocked: boolean }>('/api/owner/unlock', { method: 'POST', ...json({ pin }) }),
  lock: () => request<{ ok: boolean }>('/api/owner/lock', { method: 'POST' }),
}

/* ─────────── public demo sandbox ─────────── */
export const demoApi = {
  archetypes: () => request<unknown>('/api/demo/archetypes'),
  archetype: (id: string) => request<unknown>(`/api/demo/archetypes/${enc(id)}`),
  async onboarding(body: OnboardingInput): Promise<StyleCard> {
    const r0 = rec(await request<unknown>('/api/demo/onboarding', { method: 'POST', ...json(body) }))
    const r = r0.style_card ? rec(r0.style_card) : r0
    return {
      archetype_id: s(r.archetype_id, 'broad_athletic'),
      style_title: s(r.style_title, s(r.title, '专属风格画像')),
      subtitle: s(r.subtitle) || undefined,
      palette: arr(r.palette).map((x) => {
        const p = rec(x)
        return typeof x === 'string' ? { name: x, hex: x } : { name: s(p.name, '色'), hex: s(p.hex, '#8A857C'), ratio: n(p.ratio, 0) }
      }),
      formulas: arr(r.formulas).map((x) => (typeof x === 'string' ? x : s(rec(x).text ?? rec(x).title ?? rec(x).formula))).filter(Boolean),
      dos: strs(r.dos),
      donts: strs(r.donts),
      reference_diagram_url: s(r.reference_diagram_url) || null,
      featured_critique: r.featured_critique ? normalizeCritique(r.featured_critique) : null,
    }
  },
  async critique(body: { archetype_id: string; item_ids: string[]; weather?: Weather | null; tryon_photo_base64?: string }) {
    return normalizeCritique(await request<unknown>('/api/demo/critique', { method: 'POST', ...json(body) }))
  },
  async lookup(id: string): Promise<CritiqueResult> {
    return normalizeCritique(await request<unknown>(`/api/critiques/${enc(id)}`))
  },
}

/* ─────────── private visual critic ─────────── */
export const criticApi = {
  async review(body: {
    item_ids: string[]
    weather?: Weather | null
    occasion?: string
    allow_wishlist?: boolean
    use_vlm?: boolean
    locked_item_ids?: string[]
    tryon_photo_base64?: string
  }): Promise<CritiqueResult> {
    return normalizeCritique(await request<unknown>('/api/critic/review', { method: 'POST', ...json(body) }))
  },
  async fix(body: {
    item_ids: string[]
    weather?: Weather | null
    locked_item_ids?: string[]
    allow_wishlist?: boolean
  }): Promise<FixOption[]> {
    return normalizeFixOptions(await request<unknown>('/api/critic/fix', { method: 'POST', ...json(body) }))
  },
}

/* ─────────── daily loop ─────────── */
function formula(v: unknown, i: number): SignatureFormula {
  const r = rec(v)
  const required = n(r.required ?? r.threshold, 3)
  const wears = n(r.wears ?? r.wear_count ?? r.progress ?? r.count, 0)
  return {
    formula_id: s(r.formula_id ?? r.id, `f${i}`),
    title: s(r.title ?? r.name, '未命名公式'),
    item_ids: strs(r.item_ids ?? r.core_item_ids),
    wears,
    required,
    promoted: Boolean(r.promoted ?? r.is_signature ?? wears >= required),
    avg_rating: r.avg_rating !== undefined ? n(r.avg_rating) : undefined,
    last_worn: s(r.last_worn) || undefined,
  }
}

function formulasOf(raw: unknown): SignatureFormula[] {
  const r = rec(raw)
  if (Array.isArray(raw)) return raw.map(formula)
  const promoted = arr(r.formulas ?? r.promoted ?? r.signatures).map(formula)
  const candidates = arr(r.candidates).map((x, i) => ({ ...formula(x, i + 100), promoted: false }))
  return [...promoted, ...candidates]
}

export function normalizeCalendar(raw: unknown, month: string): DailyCalendar {
  const r = rec(raw)
  return {
    month: s(r.month, month),
    events: arr(r.events).map((x, i) => {
      const e = rec(x)
      return {
        id: s(e.id ?? e.event_id, `e${i}`),
        date: s(e.date).slice(0, 10),
        title: s(e.title) || undefined,
        item_ids: strs(e.item_ids),
        rating: n(e.rating, 0),
        would_repeat: Boolean(e.would_repeat),
        notes: s(e.notes) || undefined,
      }
    }),
    streak_days: n(r.streak_days, 0),
    laundry_items: arr(r.laundry_items).map((x) => {
      const l = rec(x)
      const item = rec(l.item)
      return {
        item_id: s(l.item_id ?? l.id ?? item.id),
        name: s(l.name ?? item.name) || undefined,
        status: s(l.status, l.needs_wash ? 'needs_wash' : 'laundry'),
        wears_since_wash: l.wears_since_wash !== undefined ? n(l.wears_since_wash) : undefined,
      }
    }).filter((x) => x.item_id),
    formulas: formulasOf(r.formulas),
  }
}

export const dailyApi = {
  checkin: (body: CheckinInput) => request<unknown>('/api/daily/checkin', { method: 'POST', ...json(body) }),
  async calendar(month: string) {
    return normalizeCalendar(await request<unknown>(`/api/daily/calendar?month=${enc(month)}`), month)
  },
  laundry: (id: string, in_laundry: boolean) =>
    request<unknown>(`/api/daily/laundry/${enc(id)}`, { method: 'POST', ...json({ in_laundry }) }),
  async formulas() {
    return formulasOf(await request<unknown>('/api/daily/formulas'))
  },
}

/* ─────────── muse bundle ─────────── */
function manifest(v: unknown, ready: boolean): MuseManifestSummary {
  const r = rec(v)
  const cards = arr(r.cards).length || n(r.card_count ?? r.cards_count ?? r.total_cards, 0)
  const images = arr(r.images).length || n(r.image_count ?? r.images_count ?? r.total_images, 0)
  return {
    ready,
    cards,
    images,
    size_bytes: r.size_bytes !== undefined || r.zip_bytes !== undefined ? n(r.size_bytes ?? r.zip_bytes) : null,
    built_at: s(r.built_at ?? r.generated_at ?? r.created_at) || null,
    version: s(r.version ?? r.bundle_version) || null,
    raw: r,
  }
}

export const museApi = {
  async status(): Promise<MuseStatus> {
    const r = rec(await request<unknown>('/api/muse/status'))
    const urls = rec(r.download_urls)
    return {
      public_ready: Boolean(r.public_ready),
      private_ready: Boolean(r.private_ready),
      public_manifest: manifest(r.public_manifest, Boolean(r.public_ready)),
      private_manifest: manifest(r.private_manifest, Boolean(r.private_ready)),
      download_urls: {
        public: s(urls.public, '/api/muse/download/public'),
        private: s(urls.private, '/api/muse/download/private'),
      },
    }
  },
  rebuild: () => request<unknown>('/api/muse/rebuild', { method: 'POST' }),
}
