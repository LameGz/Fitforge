import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import { api } from '@/api/client'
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
import { roleOf } from '@/utils/catalog'
import { SLOT } from '@/utils/layout'
import { useUiStore } from './ui'

export { SLOT }

export const SCALE_MIN = 0.25
export const SCALE_MAX = 2.6
const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v))
const round = (v: number, d = 3) => Number(v.toFixed(d))

export const useStudioStore = defineStore('studio', () => {
  const ui = useUiStore()

  /* ── data ── */
  const health = ref<Health | null>(null)
  const weather = ref<Weather | null>(null)
  const weatherError = ref('')
  const wardrobe = ref<Item[]>([])
  const wishlist = ref<Item[]>([])
  const outfits = ref<Outfit[]>([])
  const profile = ref<Profile | null>(null)
  const analysis = ref<ProfileAnalysis | null>(null)
  const booting = ref(true)
  const offline = ref(false)

  /* ── canvas ── */
  const placed = ref<Placement[]>([])
  const selectedId = ref<string | null>(null)
  const anchorId = ref<string | null>(null)
  const lookTitle = ref('')
  const evaluation = ref<Evaluation | null>(null)
  const evaluating = ref(false)

  /* ── recommendations ── */
  const occasion = ref('daily')
  const targetStyle = ref('clean_relaxed')
  const needBag = ref(false)
  const includeWishlist = ref(true)
  const recommendations = ref<Recommendation[]>([])
  const activeTier = ref<string | null>(null)
  const recommending = ref(false)

  const lookup = computed(() => {
    const m = new Map<string, Item>()
    wishlist.value.forEach((i) => m.set(i.id, { ...i, is_wishlist: true }))
    wardrobe.value.forEach((i) => m.set(i.id, i))
    return m
  })
  const itemById = (id: string) => lookup.value.get(id)
  const placedItems = computed(() =>
    placed.value.map((p) => ({ p, item: itemById(p.item_id) })).filter((x): x is { p: Placement; item: Item } => !!x.item),
  )
  const placedWishItems = computed(() => placedItems.value.filter((x) => x.item.is_wishlist).map((x) => x.item))
  const selected = computed(() => placed.value.find((p) => p.item_id === selectedId.value) ?? null)
  const selectedItem = computed(() => (selectedId.value ? itemById(selectedId.value) ?? null : null))
  const isPlaced = (id: string) => placed.value.some((p) => p.item_id === id)

  /* ── bootstrap ── */
  async function bootstrap() {
    booting.value = true
    const results = await Promise.allSettled([
      api.health().then((h) => (health.value = h)),
      refreshItems(),
      refreshOutfits(),
      api.profile().then((r) => {
        profile.value = r.profile
        analysis.value = r.analysis
      }),
    ])
    offline.value = results.every((r) => r.status === 'rejected')
    if (offline.value) ui.toast('未连接到本地服务 127.0.0.1:8765', 'error', 4200)
    booting.value = false
    refreshWeather(profile.value?.city || '南通')
  }

  async function refreshItems() {
    const [w, s] = await Promise.all([api.items(), api.wishlist()])
    wardrobe.value = w.items
    wishlist.value = s.items.map((i) => ({ ...i, is_wishlist: true }))
  }
  async function refreshOutfits() {
    outfits.value = (await api.outfits()).outfits
  }
  async function refreshHealth() {
    try {
      health.value = await api.health()
    } catch {
      /* offline */
    }
  }
  async function refreshWeather(city: string) {
    weatherError.value = ''
    try {
      weather.value = await api.weather(city)
    } catch (e) {
      weatherError.value = (e as Error).message
    }
  }

  /* ── canvas ops ── */
  const topZ = () => placed.value.reduce((m, p) => Math.max(m, p.z), 0)
  const bottomZ = () => placed.value.reduce((m, p) => Math.min(m, p.z), 1000)

  function addToCanvas(id: string, opts: { silent?: boolean } = {}) {
    const item = itemById(id)
    if (!item) return
    if (isPlaced(id)) {
      selectedId.value = id
      return
    }
    const role = roleOf(item)
    const slot = SLOT[role] ?? SLOT.top
    const dupes = placed.value.filter((p) => p.role === role).length
    placed.value.push({
      item_id: id,
      role,
      x: round(clamp(slot.x + dupes * 0.07, 0.08, 0.92)),
      y: round(clamp(slot.y + dupes * 0.05, 0.08, 0.92)),
      scale: slot.scale,
      rotation: slot.rotation,
      z: Math.max(slot.z, topZ() + 1),
    })
    selectedId.value = id
    if (!opts.silent) ui.toast(`已放上画布 · ${item.name}`)
  }

  function toggleOnCanvas(id: string) {
    if (isPlaced(id)) removeFromCanvas(id)
    else addToCanvas(id, { silent: true })
  }

  function removeFromCanvas(id: string) {
    placed.value = placed.value.filter((p) => p.item_id !== id)
    if (selectedId.value === id) selectedId.value = null
    if (anchorId.value === id) anchorId.value = null
  }

  function clearCanvas() {
    placed.value = []
    selectedId.value = null
    activeTier.value = null
    lookTitle.value = ''
  }

  function updatePlacement(id: string, patch: Partial<Placement>) {
    const p = placed.value.find((x) => x.item_id === id)
    if (!p) return
    if (patch.x !== undefined) p.x = round(clamp(patch.x, 0.04, 0.96))
    if (patch.y !== undefined) p.y = round(clamp(patch.y, 0.04, 0.96))
    if (patch.scale !== undefined) p.scale = round(clamp(patch.scale, SCALE_MIN, SCALE_MAX), 2)
    if (patch.rotation !== undefined) p.rotation = Math.round(((patch.rotation + 540) % 360) - 180)
    if (patch.z !== undefined) p.z = patch.z
  }

  function nudgeSelected(patch: { scale?: number; rotation?: number }) {
    const p = selected.value
    if (!p) return
    updatePlacement(p.item_id, {
      scale: patch.scale !== undefined ? p.scale * patch.scale : undefined,
      rotation: patch.rotation !== undefined ? p.rotation + patch.rotation : undefined,
    })
  }

  function bringToFront(id = selectedId.value) {
    if (id) updatePlacement(id, { z: topZ() + 10 })
  }
  function sendToBack(id = selectedId.value) {
    if (id) updatePlacement(id, { z: Math.max(1, bottomZ() - 10) })
  }

  function setAnchor(id = selectedId.value) {
    if (!id) return
    anchorId.value = anchorId.value === id ? null : id
    if (anchorId.value) {
      bringToFront(id)
      ui.toast(`已锁定主角 · ${itemById(id)?.name ?? ''}，生成方案将围绕它展开`, 'success')
    }
  }

  async function autoLayout() {
    if (!placed.value.length) return
    try {
      const res = await api.autoLayout(placed.value.map((p) => p.item_id))
      placed.value = res.items
      ui.toast('已按层位智能排版')
    } catch (e) {
      ui.toast((e as Error).message, 'error')
    }
  }

  function loadPlacements(items: Placement[], title = '', tier: string | null = null) {
    placed.value = items.filter((p) => itemById(p.item_id)).map((p) => ({ ...p }))
    selectedId.value = null
    lookTitle.value = title
    activeTier.value = tier
  }

  /** Load an arbitrary id list (AI advisor, wishlist pairings). Uses backend auto-layout. */
  async function loadIds(ids: string[], title = '', placements?: Placement[]) {
    const valid = Array.from(new Set(ids)).filter((id) => itemById(id))
    if (!valid.length) {
      ui.toast('这些单品不在衣橱或待购清单中', 'error')
      return false
    }
    if (placements?.length) {
      loadPlacements(placements, title)
      return true
    }
    try {
      const res = await api.autoLayout(valid)
      loadPlacements(res.items, title)
    } catch {
      clearCanvas()
      valid.forEach((id) => addToCanvas(id, { silent: true }))
      lookTitle.value = title
    }
    return true
  }

  function loadRecommendation(rec: Recommendation) {
    loadPlacements(rec.items, rec.title, rec.tier)
    evaluation.value = rec.evaluation
  }

  function loadOutfit(o: Outfit) {
    loadPlacements(o.items, o.title)
  }

  async function saveCurrent(title?: string) {
    if (!placed.value.length) {
      ui.toast('画布还是空的', 'error')
      return
    }
    try {
      const res = await api.saveOutfit({
        title: title || lookTitle.value || `Look · ${new Date().toLocaleDateString('zh-CN')}`,
        occasion: occasion.value,
        canvas: { aspect_ratio: '3:4', background: '#F4F1EA' },
        items: placed.value,
      })
      outfits.value = [res.outfit, ...outfits.value.filter((o) => o.id !== res.outfit.id)]
      ui.toast('已收进画册', 'success')
    } catch (e) {
      ui.toast((e as Error).message, 'error')
    }
  }

  async function deleteOutfit(id: string) {
    await api.deleteOutfit(id)
    outfits.value = outfits.value.filter((o) => o.id !== id)
  }

  /* ── evaluation (debounced on composition change) ── */
  let evalTimer = 0
  let evalSeq = 0
  const compositionKey = computed(() => placed.value.map((p) => p.item_id).sort().join('|'))
  watch([compositionKey, weather], () => {
    window.clearTimeout(evalTimer)
    if (!placed.value.length) {
      evaluation.value = null
      return
    }
    evalTimer = window.setTimeout(runEvaluate, 220)
  })

  async function runEvaluate() {
    const seq = ++evalSeq
    evaluating.value = true
    try {
      const res = await api.evaluate(
        placed.value.map((p) => p.item_id),
        weather.value,
      )
      if (seq === evalSeq) evaluation.value = res
    } catch (e) {
      if (seq === evalSeq) ui.toast((e as Error).message, 'error')
    } finally {
      if (seq === evalSeq) evaluating.value = false
    }
  }

  async function recommend() {
    recommending.value = true
    try {
      const res = await api.recommend({
        occasion: occasion.value,
        target_style: targetStyle.value,
        anchor_item_id: anchorId.value,
        weather: weather.value,
        include_wishlist: includeWishlist.value,
        need_bag: needBag.value,
      })
      recommendations.value = res.recommendations
      if (!res.recommendations.length) ui.toast('当前条件下没有可行组合，试试取消主角锁定', 'error')
      else loadRecommendation(res.recommendations[0])
    } catch (e) {
      ui.toast((e as Error).message, 'error')
    } finally {
      recommending.value = false
    }
  }

  /* ── wardrobe ops ── */
  async function upload(files: File[], opts: UploadOptions) {
    const res = await api.upload(files, opts)
    wardrobe.value = [...res.created, ...wardrobe.value.filter((i) => !res.created.some((c) => c.id === i.id))]
    refreshHealth()
    return res.created
  }

  function replaceItem(item: Item) {
    const idx = wardrobe.value.findIndex((i) => i.id === item.id)
    if (idx >= 0) wardrobe.value.splice(idx, 1, item)
  }

  async function patchItem(id: string, patch: Partial<Item>) {
    const res = await api.patchItem(id, patch)
    replaceItem(res.item)
    return res.item
  }
  async function recut(id: string, mode: string) {
    const res = await api.recut(id, mode)
    replaceItem(res.item)
    return res.item
  }
  async function analyze(id: string) {
    const res = await api.analyzeGarment(id)
    replaceItem(res.item)
    return res.item
  }
  async function deleteItem(id: string) {
    await api.deleteItem(id)
    wardrobe.value = wardrobe.value.filter((i) => i.id !== id)
    removeFromCanvas(id)
    refreshHealth()
  }
  async function promote(id: string) {
    const res = await api.promote(id)
    wishlist.value = wishlist.value.filter((i) => i.id !== id)
    wardrobe.value = [res.promoted, ...wardrobe.value]
    refreshHealth()
    ui.toast(`已购入库 · ${res.promoted.name}`, 'success')
  }

  /* ── profile ── */
  async function saveProfile(patch: Partial<Profile>) {
    const res = await api.putProfile(patch)
    profile.value = res.profile
    analysis.value = res.analysis
    ui.toast('体态档案已保存', 'success')
  }
  async function uploadProfilePhoto(slot: 'full_body' | 'face_portrait', file: File) {
    const res = await api.profilePhoto(slot, file)
    profile.value = res.profile
  }

  return {
    // data
    health, weather, weatherError, wardrobe, wishlist, outfits, profile, analysis, booting, offline,
    // canvas
    placed, selectedId, anchorId, lookTitle, evaluation, evaluating,
    placedItems, placedWishItems, selected, selectedItem,
    // recs
    occasion, targetStyle, needBag, includeWishlist, recommendations, activeTier, recommending,
    // getters
    itemById, isPlaced,
    // actions
    bootstrap, refreshItems, refreshOutfits, refreshHealth, refreshWeather,
    addToCanvas, toggleOnCanvas, removeFromCanvas, clearCanvas, updatePlacement, nudgeSelected,
    bringToFront, sendToBack, setAnchor, autoLayout, loadPlacements, loadIds, loadRecommendation,
    loadOutfit, saveCurrent, deleteOutfit, recommend,
    upload, patchItem, recut, analyze, deleteItem, promote, saveProfile, uploadProfilePhoto,
  }
})
