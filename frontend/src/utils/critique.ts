/* ──────────────────────────────────────────────────────────────
 * Tolerant normalisers for v2 payloads + critic presentation helpers.
 * Every backend response is passed through these so the UI never
 * crashes on a missing field, and never invents evidence.
 * ────────────────────────────────────────────────────────────── */
import type { Item, Placement, Swatch } from '@/types'
import type {
  ColorRatio,
  CritiqueAfter,
  CritiqueDim,
  CritiqueFatal,
  CritiqueFix,
  CritiqueReference,
  CritiqueResult,
  DimKey,
  FixOption,
  Grade,
} from '@/types/v2'

export const rec = (v: unknown): Record<string, unknown> =>
  v && typeof v === 'object' && !Array.isArray(v) ? (v as Record<string, unknown>) : {}
export const arr = (v: unknown): unknown[] => (Array.isArray(v) ? v : [])
export const s = (v: unknown, fb = ''): string => (typeof v === 'string' ? v : typeof v === 'number' ? String(v) : fb)
export const n = (v: unknown, fb = 0): number => {
  const x = typeof v === 'number' ? v : typeof v === 'string' ? Number(v) : NaN
  return Number.isFinite(x) ? x : fb
}
export const strs = (v: unknown): string[] => arr(v).map((x) => s(x)).filter(Boolean)

export const DIM_ORDER: DimKey[] = ['silhouette', 'color', 'layering', 'texture', 'context']
export const DIM_LABEL: Record<DimKey, string> = {
  silhouette: '轮廓几何',
  color: '色彩逻辑',
  layering: '层次露出',
  texture: '材质反差',
  context: '体态气象',
}
export const DIM_EN: Record<DimKey, string> = {
  silhouette: 'Silhouette',
  color: 'Colour',
  layering: 'Layering',
  texture: 'Texture',
  context: 'Context',
}

export const FATAL_LABEL: Record<string, string> = {
  C1: '轮廓失衡',
  C2: '腰线失踪',
  C3: '色彩断层',
  C4: '层次糊成一片',
  C5: '场景/气象错位',
}

export function gradeOf(score: number): Grade {
  if (score >= 92) return 'S'
  if (score >= 84) return 'A'
  if (score >= 74) return 'B'
  return 'C'
}

export const GRADE_COLOR: Record<string, string> = {
  S: '#B3261E',
  A: '#9A4A32',
  B: '#3B4A6B',
  C: '#6F6A63',
}
export const gradeColor = (g: string) => GRADE_COLOR[g] ?? GRADE_COLOR.C

export const GRADE_WORD: Record<string, string> = {
  S: '直接出门',
  A: '差一口气',
  B: '能穿不出彩',
  C: '建议重来',
}

export interface EvidenceMeta {
  label: string
  short: string
  tone: 'vlm' | 'offline' | 'demo'
  desc: string
}

export function evidenceOf(c: Pick<CritiqueResult, 'mode' | 'local_note'>): EvidenceMeta {
  if (c.mode === 'vlm')
    return { label: 'VLM 真看图验收', short: 'VLM', tone: 'vlm', desc: '国产视觉大模型真实读取了拼图 / 试穿照片后给出的判断。' }
  if (c.mode === 'demo_precomputed')
    return {
      label: '预计算体验演示',
      short: 'DEMO',
      tone: 'demo',
      desc: '推广体验版的示范造型，结果为事先计算好的真实验收记录，非实时看图。',
    }
  return {
    label: '离线几何验收',
    short: 'OFFLINE',
    tone: 'offline',
    desc: c.local_note || '基于单品结构参数、色板与 3:4 几何锚点的规则引擎验收，未调用视觉大模型。',
  }
}

function swatches(v: unknown): Swatch[] {
  return arr(v)
    .map((x) => {
      const r = rec(x)
      return { name: s(r.name, '色'), hex: s(r.hex, '#8A857C'), ratio: n(r.ratio, 0) }
    })
    .filter((x) => /^#?[0-9a-f]{3,8}$/i.test(x.hex.replace('#', '')))
}

function dim(v: unknown, key: DimKey): CritiqueDim {
  const r = rec(v)
  return { label: s(r.label, DIM_LABEL[key]), score: Math.round(n(r.score, 0)), note: s(r.note) }
}

function dims(v: unknown): Record<DimKey, CritiqueDim> {
  const r = rec(v)
  return Object.fromEntries(DIM_ORDER.map((k) => [k, dim(r[k], k)])) as Record<DimKey, CritiqueDim>
}

function partialDims(v: unknown): Partial<Record<DimKey, CritiqueDim>> {
  const r = rec(v)
  const out: Partial<Record<DimKey, CritiqueDim>> = {}
  DIM_ORDER.forEach((k) => {
    if (r[k]) out[k] = dim(r[k], k)
  })
  return out
}

function bbox(v: unknown): [number, number, number, number] {
  const a = arr(v).map((x) => n(x, 0))
  if (a.length < 4) return [0.4, 0.4, 0.2, 0.2]
  // accept pixel-ish values by clamping into 0..1
  const c = a.map((x) => (x > 1 ? x / 100 : x)).map((x) => Math.min(1, Math.max(0, x)))
  return [c[0], c[1], c[2], c[3]]
}

function fatal(v: unknown, i: number): CritiqueFatal {
  const r = rec(v)
  const code = s(r.code, `C${i + 1}`).split('|')[0].trim() || `C${i + 1}`
  return {
    code,
    severity: n(r.severity, 1),
    bbox: bbox(r.bbox),
    region: s(r.region),
    seen: s(r.seen),
    why: s(r.why),
    rule_ids: strs(r.rule_ids),
  }
}

function fix(v: unknown): CritiqueFix | null {
  const r = rec(v)
  if (!Object.keys(r).length) return null
  return {
    action: s(r.action, 'swap'),
    target_item_id: s(r.target_item_id) || null,
    replacement_item_id: s(r.replacement_item_id) || null,
    instruction: s(r.instruction),
    expected_delta: Math.round(n(r.expected_delta, 0)),
  }
}

function placements(v: unknown): Placement[] | undefined {
  const a = arr(v)
    .map((x) => rec(x))
    .filter((r) => s(r.item_id) && r.x !== undefined)
    .map((r) => ({
      item_id: s(r.item_id),
      role: s(r.role) || undefined,
      x: n(r.x, 0.5),
      y: n(r.y, 0.5),
      scale: n(r.scale, 1),
      rotation: n(r.rotation, 0),
      z: n(r.z, 100),
    }))
  return a.length ? a : undefined
}

function after(v: unknown): CritiqueAfter | null {
  const r = rec(v)
  if (!Object.keys(r).length) return null
  const overall = Math.round(n(r.overall, 0))
  const items = arr(r.items).filter((x) => rec(x).id) as Item[]
  return {
    item_ids: strs(r.item_ids).filter((x) => x !== '...'),
    items,
    placements: placements(r.placements ?? r.canvas_items),
    overall,
    grade: s(r.grade) || gradeOf(overall),
    dims: partialDims(r.dims),
    headline: s(r.headline),
  }
}

function colorRatio(v: unknown): ColorRatio | null {
  const r = rec(v)
  if (!Object.keys(r).length) return null
  return { base: swatches(r.base), bridge: swatches(r.bridge), accent: swatches(r.accent), temp: s(r.temp) || undefined }
}

function reference(v: unknown): CritiqueReference {
  const r = rec(v)
  return {
    card_id: s(r.card_id, 'AN'),
    title: s(r.title, '视觉解剖图版'),
    image: s(r.image),
    license: s(r.license) || undefined,
    matched_on: strs(r.matched_on),
    comparison_note: s(r.comparison_note),
  }
}

export function normalizeCritique(raw: unknown): CritiqueResult {
  const r0 = rec(raw)
  // some endpoints may wrap: { critique: {...} }
  const r = r0.critique && typeof r0.critique === 'object' ? rec(r0.critique) : r0
  const overall = Math.round(n(r.overall, n(r.score, 0)))
  const ev = rec(r.evidence)
  return {
    version: s(r.version, '2.0.0'),
    critique_id: s(r.critique_id) || s(r.id),
    mode: s(r.mode, 'offline'),
    evidence_level: s(r.evidence_level, 'metadata_only'),
    asset_quality: s(r.asset_quality, 'mixed_assets'),
    archetype_id: s(r.archetype_id) || undefined,
    overall,
    grade: s(r.grade) || gradeOf(overall),
    headline: s(r.headline),
    dims: dims(r.dims),
    fatal: arr(r.fatal).map(fatal).slice(0, 5),
    one_fix: fix(r.one_fix),
    after: after(r.after),
    color_ratio: colorRatio(r.color_ratio),
    anchors: Object.fromEntries(Object.entries(rec(r.anchors)).map(([k, v]) => [k, s(v)])),
    references: arr(r.references).map(reference),
    collage_url: s(r.collage_url) || null,
    wear_actions: strs(r.wear_actions),
    evidence: { observed: strs(ev.observed), inferred: strs(ev.inferred) },
    legacy_scores: Object.keys(rec(r.legacy_scores)).length
      ? (Object.fromEntries(Object.entries(rec(r.legacy_scores)).map(([k, v]) => [k, n(v)])) as Record<string, number>)
      : undefined,
    item_ids: strs(r.item_ids).length ? strs(r.item_ids) : undefined,
    placements: placements(r.placements ?? r.canvas_items),
    items: arr(r.items).filter((x) => rec(x).id) as Item[],
    created_at: s(r.created_at) || undefined,
    local_note: s(r.local_note) || undefined,
  }
}

export function normalizeFixOptions(raw: unknown): FixOption[] {
  const r = rec(raw)
  const list = arr(r.options ?? r.fixes ?? r.repairs ?? raw)
  return list
    .map((x) => {
      const o = rec(x)
      const one = fix(o.one_fix ?? o.fix ?? o)
      if (!one) return null
      const a = after(o.after)
      return {
        one_fix: one,
        after: a,
        delta: Math.round(n(o.delta, n(o.score_delta, one.expected_delta))),
        rationale: s(o.rationale ?? o.why) || undefined,
      } as FixOption
    })
    .filter((x): x is FixOption => !!x)
    .slice(0, 3)
}

/** Treat `after` as a fresh critique (used after "应用到画布"). */
export function promoteAfter(c: CritiqueResult): CritiqueResult | null {
  if (!c.after) return null
  const a = c.after
  const mergedDims = { ...c.dims }
  DIM_ORDER.forEach((k) => {
    if (a.dims[k]) mergedDims[k] = a.dims[k] as CritiqueDim
  })
  return {
    ...c,
    critique_id: c.critique_id ? `${c.critique_id}` : '',
    overall: a.overall,
    grade: a.grade,
    headline: a.headline || c.headline,
    dims: mergedDims,
    fatal: [],
    one_fix: null,
    after: null,
    item_ids: a.item_ids.length ? a.item_ids : c.item_ids,
    placements: a.placements ?? c.placements,
  }
}

/** Compute next id list from a one_fix. */
export function applyFixIds(ids: string[], f: CritiqueFix | null, afterIds?: string[]): string[] {
  if (afterIds && afterIds.length) return afterIds
  if (!f) return ids
  const out = [...ids]
  if (f.action === 'remove' && f.target_item_id) return out.filter((x) => x !== f.target_item_id)
  if (f.action === 'add' && f.replacement_item_id) return out.includes(f.replacement_item_id) ? out : [...out, f.replacement_item_id]
  if (f.target_item_id && f.replacement_item_id) {
    const i = out.indexOf(f.target_item_id)
    if (i >= 0) out.splice(i, 1, f.replacement_item_id)
    else out.push(f.replacement_item_id)
  }
  return out
}

export const FIX_VERB: Record<string, string> = {
  swap: '换掉',
  tuck: '扎进',
  open: '敞开',
  roll: '卷起',
  add: '加上',
  remove: '拿掉',
}

/** ≤22 char roast line (headline is usually longer; take first clause). */
export function roast(c: Pick<CritiqueResult, 'headline'>, max = 22): string {
  const h = (c.headline || '').trim()
  if (!h) return ''
  if ([...h].length <= max) return h
  const cut = h.split(/[，,。；;！!]/).filter(Boolean)
  let out = ''
  for (const part of cut) {
    const next = out ? `${out}，${part}` : part
    if ([...next].length > max) break
    out = next
  }
  if (!out) out = [...h].slice(0, max - 1).join('') + '…'
  return out
}

export function flattenColorRatio(cr: ColorRatio | null): { swatch: Swatch; tier: 'base' | 'bridge' | 'accent' }[] {
  if (!cr) return []
  return [
    ...cr.base.map((swatch) => ({ swatch, tier: 'base' as const })),
    ...cr.bridge.map((swatch) => ({ swatch, tier: 'bridge' as const })),
    ...cr.accent.map((swatch) => ({ swatch, tier: 'accent' as const })),
  ]
}

export function shareUrlFor(id: string): string {
  return `${location.origin}/m/r/${encodeURIComponent(id)}`
}

export async function fileToJpegBase64(file: File, max = 1280, quality = 0.85): Promise<string> {
  const url = URL.createObjectURL(file)
  try {
    const img = await new Promise<HTMLImageElement>((resolve, reject) => {
      const i = new Image()
      i.onload = () => resolve(i)
      i.onerror = () => reject(new Error('图片无法读取'))
      i.src = url
    })
    const k = Math.min(1, max / Math.max(img.naturalWidth, img.naturalHeight))
    const c = document.createElement('canvas')
    c.width = Math.round(img.naturalWidth * k)
    c.height = Math.round(img.naturalHeight * k)
    const ctx = c.getContext('2d')
    if (!ctx) throw new Error('浏览器不支持 Canvas')
    ctx.drawImage(img, 0, 0, c.width, c.height)
    return c.toDataURL('image/jpeg', quality)
  } finally {
    URL.revokeObjectURL(url)
  }
}
