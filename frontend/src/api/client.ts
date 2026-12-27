import type {
  Evaluation,
  Health,
  Item,
  Outfit,
  Placement,
  Profile,
  ProfileAnalysis,
  Recommendation,
  UploadOptions,
  Weather,
} from '@/types'

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

/* ── privacy guard ──
 * In `public_demo` mode the session store installs a predicate that blocks any
 * private endpoint at the network layer (belt-and-braces on top of the UI never
 * rendering private surfaces). */
let privacyGuard: ((path: string) => boolean) | null = null
export function setPrivacyGuard(fn: ((path: string) => boolean) | null) {
  privacyGuard = fn
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  if (privacyGuard && privacyGuard(path)) {
    throw new ApiError(451, '推广体验模式已屏蔽私人数据请求')
  }
  const headers = new Headers(init.headers)
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  let res: Response
  try {
    res = await fetch(path, { credentials: 'same-origin', ...init, headers })
  } catch {
    throw new ApiError(0, '无法连接本地服务（127.0.0.1:8765），请确认后端已启动')
  }
  const text = await res.text()
  let data: unknown = null
  if (text) {
    try {
      data = JSON.parse(text)
    } catch {
      data = text
    }
  }
  if (!res.ok) {
    const detail =
      data && typeof data === 'object' && 'detail' in data
        ? (data as { detail: unknown }).detail
        : data
    const msg = typeof detail === 'string' ? detail : detail ? JSON.stringify(detail) : res.statusText
    throw new ApiError(res.status, msg || `HTTP ${res.status}`)
  }
  return data as T
}

export const json = (body: unknown): RequestInit => ({ body: JSON.stringify(body) })
export const asRecord = (v: unknown): Record<string, unknown> =>
  v && typeof v === 'object' ? (v as Record<string, unknown>) : {}
export const str = (v: unknown, fallback = ''): string => (typeof v === 'string' ? v : fallback)

/* ─────────────────────────── core ─────────────────────────── */
export const api = {
  health: () => request<Health>('/api/health'),
  weather: (city: string) => request<Weather>(`/api/weather?city=${encodeURIComponent(city)}`),
  knowledge: () => request<Record<string, unknown>>('/api/knowledge'),

  items: () => request<{ items: Item[]; count: number }>('/api/items'),
  wishlist: () => request<{ items: Item[]; count: number }>('/api/wishlist'),
  promote: (id: string) =>
    request<{ promoted: Item }>(`/api/wishlist/${encodeURIComponent(id)}/promote`, { method: 'POST' }),

  upload(files: File[], opts: UploadOptions) {
    const fd = new FormData()
    files.forEach((f) => fd.append('files', f, f.name))
    fd.append('group', opts.group)
    fd.append('layer_role', opts.layer_role)
    fd.append('fit', opts.fit)
    fd.append('cutout_mode', opts.cutout_mode)
    fd.append('auto_tag_with_vlm', String(opts.auto_tag_with_vlm))
    return request<{ created: Item[]; count: number }>('/api/items/upload', { method: 'POST', body: fd })
  },
  patchItem: (id: string, patch: Partial<Item>) =>
    request<{ item: Item }>(`/api/items/${encodeURIComponent(id)}`, { method: 'PATCH', ...json(patch) }),
  recut: (id: string, mode: string) =>
    request<{ item: Item }>(`/api/items/${encodeURIComponent(id)}/recut?mode=${encodeURIComponent(mode)}`, {
      method: 'POST',
    }),
  async analyzeGarment(id: string) {
    try {
      return await request<{ item: Item }>(`/api/llm/analyze-garment/${encodeURIComponent(id)}`, { method: 'POST' })
    } catch (e) {
      if (e instanceof ApiError && (e.status === 404 || e.status === 405)) {
        return request<{ item: Item }>(`/api/items/${encodeURIComponent(id)}/analyze`, { method: 'POST' })
      }
      throw e
    }
  },
  deleteItem: (id: string) => request<{ deleted: string }>(`/api/items/${encodeURIComponent(id)}`, { method: 'DELETE' }),

  evaluate: (item_ids: string[], weather: Weather | null) =>
    request<Evaluation>('/api/outfits/evaluate', { method: 'POST', ...json({ item_ids, weather }) }),
  recommend: (body: {
    occasion: string
    target_style: string
    anchor_item_id: string | null
    weather: Weather | null
    include_wishlist: boolean
    need_bag: boolean
  }) =>
    request<{ recommendations: Recommendation[]; count: number }>('/api/outfits/recommend', {
      method: 'POST',
      ...json(body),
    }),
  autoLayout: (item_ids: string[]) =>
    request<{ items: Placement[] }>('/api/outfits/auto-layout', { method: 'POST', ...json({ item_ids }) }),

  outfits: () => request<{ outfits: Outfit[] }>('/api/outfits'),
  saveOutfit: (o: Partial<Outfit>) => request<{ outfit: Outfit }>('/api/outfits', { method: 'POST', ...json(o) }),
  deleteOutfit: (id: string) => request<{ deleted: string }>(`/api/outfits/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  feedback: (id: string, feedback: string) =>
    request<{ ok: boolean }>(`/api/outfits/${encodeURIComponent(id)}/feedback`, { method: 'POST', ...json({ feedback }) }),

  profile: () => request<{ profile: Profile; analysis: ProfileAnalysis }>('/api/profile'),
  putProfile: (p: Partial<Profile>) =>
    request<{ profile: Profile; analysis: ProfileAnalysis }>('/api/profile', { method: 'PUT', ...json(p) }),
  profilePhoto(slot: 'full_body' | 'face_portrait', file: File) {
    const fd = new FormData()
    fd.append('file', file, file.name)
    return request<{ url: string; profile: Profile }>(`/api/profile/photo/${slot}`, { method: 'POST', body: fd })
  },
}
