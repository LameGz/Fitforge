import type { CategoryKey, Item, LayerRole, Group, Fit } from '@/types'

export const CATEGORIES: { key: CategoryKey; label: string }[] = [
  { key: 'all', label: '全部' },
  { key: 'outer', label: '外套' },
  { key: 'knit', label: '针织' },
  { key: 'shirt', label: '衬衫' },
  { key: 'base', label: '打底' },
  { key: 'bottom', label: '下装' },
  { key: 'shoes', label: '鞋履' },
  { key: 'acc', label: '配饰' },
]

const KNIT_TYPES = new Set(['sweater', 'cardigan', 'pullover', 'knit', 'polo', 'vest', 'hoodie', 'sweatshirt'])
const SHIRT_TYPES = new Set(['shirt', 'overshirt', 'blouse'])

export function categoryOf(item: Item): Exclude<CategoryKey, 'all'> {
  const g = item.category?.group
  const t = (item.category?.type || '').toLowerCase()
  const sub = (item.category?.subtype || '').toLowerCase()
  if (g === 'shoes') return 'shoes'
  if (g === 'bag' || g === 'accessory') return 'acc'
  if (g === 'bottom') return 'bottom'
  if (SHIRT_TYPES.has(t)) return 'shirt'
  if (KNIT_TYPES.has(t) || /knit|mockneck|fleece/.test(sub)) return 'knit'
  if (g === 'outerwear') return 'outer'
  return 'base'
}

export function inCategory(item: Item, key: CategoryKey): boolean {
  return key === 'all' || categoryOf(item) === key
}

export const OCCASIONS = [
  { value: 'daily', label: '日常' },
  { value: 'office', label: '通勤' },
  { value: 'date', label: '约会' },
  { value: 'weekend', label: '周末' },
  { value: 'travel', label: '出行' },
]

export const STYLES = [
  { value: 'clean_relaxed', label: '干净松弛' },
  { value: 'subtle_elegant', label: '低调雅致' },
  { value: 'retro_classic', label: '复古经典' },
  { value: 'sharp_dark', label: '利落暗调' },
  { value: 'workwear', label: '硬朗工装' },
]

export const ROUTE_META: Record<string, { letter: string; label: string }> = {
  safe: { letter: 'A', label: '稳妥' },
  physique: { letter: 'B', label: '倒三角' },
  contrast: { letter: 'C', label: '创意反差' },
  wishlist_delta: { letter: 'D', label: '添置推演' },
}

export const GROUP_OPTIONS: { value: Group; label: string; role: LayerRole }[] = [
  { value: 'outerwear', label: '外套', role: 'outerwear' },
  { value: 'top', label: '上衣 / 打底', role: 'top' },
  { value: 'bottom', label: '下装', role: 'bottom' },
  { value: 'shoes', label: '鞋履', role: 'shoes' },
  { value: 'bag', label: '包袋', role: 'bag' },
  { value: 'accessory', label: '配饰', role: 'accessory' },
  { value: 'one_piece', label: '连体', role: 'one_piece' },
]

export const ROLE_OPTIONS: { value: LayerRole; label: string }[] = [
  { value: 'top', label: '内搭' },
  { value: 'mid_layer', label: '中间层' },
  { value: 'outerwear', label: '外层' },
  { value: 'bottom', label: '下装' },
  { value: 'shoes', label: '鞋履' },
  { value: 'bag', label: '包袋' },
  { value: 'accessory', label: '配饰' },
  { value: 'one_piece', label: '连体' },
]

export const FIT_OPTIONS: { value: Fit; label: string }[] = [
  { value: 'slim', label: '修身' },
  { value: 'regular', label: '常规' },
  { value: 'relaxed', label: '宽松' },
  { value: 'oversized', label: '廓形' },
]

export const PRIORITY_RANK: Record<string, number> = { 'S+': 0, S: 1, 'A+': 2, A: 3 }

export function primaryHex(item: Item): string {
  return item.appearance?.palette?.[0]?.hex ?? '#8A857C'
}

function busted(src: string, item: Item): string {
  if (!src || src.startsWith('data:') || src.startsWith('blob:')) return src
  const bust = encodeURIComponent(String(item.provenance?.updated_at ?? '1'))
  return `${src}${src.includes('?') ? '&' : '?'}v=${bust}`
}

export function thumbOf(item: Item): string {
  return busted(item.assets?.thumbnail || item.assets?.cutout || '', item)
}

export function cutoutOf(item: Item): string {
  return busted(item.assets?.cutout || item.assets?.thumbnail || '', item)
}

/** Laundry / wash state from inventory (v2 daily loop). */
export function laundryState(item: Item): 'laundry' | 'needs_wash' | null {
  const inv = item.inventory ?? {}
  if (inv.status === 'laundry') return 'laundry'
  if (inv.needs_wash === true) return 'needs_wash'
  return null
}

export function roleOf(item: Item): string {
  return String(item.styling?.layer_role || item.category?.group || 'top')
}

export function fmt(n: number | null | undefined, digits = 0): string {
  if (n === null || n === undefined || Number.isNaN(n)) return '—'
  return Number(n).toFixed(digits)
}

export function uid(prefix = 'm'): string {
  return `${prefix}_${Date.now().toString(36)}${Math.random().toString(36).slice(2, 7)}`
}

export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    const ta = document.createElement('textarea')
    ta.value = text
    ta.style.position = 'fixed'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.select()
    const ok = document.execCommand('copy')
    ta.remove()
    return ok
  }
}
