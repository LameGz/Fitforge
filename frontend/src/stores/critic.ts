import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { criticApi, demoApi } from '@/api/v2'
import {
  autoDemoPlacements,
  buildLocalDemoCritique,
  buildLocalStyleCard,
  LOCAL_DEMO_ARCHETYPES,
} from '@/demo/sandbox'
import type { Item, Placement, Weather } from '@/types'
import type {
  ArchetypeId,
  CritiqueResult,
  DemoArchetype,
  FixOption,
  OnboardingInput,
  StyleCard,
} from '@/types/v2'
import { arr, n, normalizeCritique, promoteAfter, rec, s } from '@/utils/critique'
import { useUiStore } from './ui'

const STYLE_CARD_KEY = 'fitforge_style_card_v2'

function loadSavedStyleCard(): StyleCard | null {
  try {
    const raw = localStorage.getItem(STYLE_CARD_KEY)
    return raw ? (JSON.parse(raw) as StyleCard) : null
  } catch {
    return null
  }
}

function normalizeArchetype(raw: unknown, idx: number): DemoArchetype {
  const r = rec(raw)
  const fallback = LOCAL_DEMO_ARCHETYPES[idx] ?? LOCAL_DEMO_ARCHETYPES[0]
  const id = s(r.archetype_id ?? r.id, fallback.archetype_id)
  const localMatch = LOCAL_DEMO_ARCHETYPES.find((a) => a.archetype_id === id) ?? fallback
  const items = arr(r.items ?? r.wardrobe).filter((x) => rec(x).id) as Item[]
  const looksRaw = arr(r.looks ?? r.featured_looks)
  const looks = looksRaw.length
    ? looksRaw.map((l, i) => {
        const lr = rec(l)
        return {
          look_id: s(lr.look_id ?? lr.id, `${id}_look_${i}`),
          title: s(lr.title, `示范造型 ${i + 1}`),
          item_ids: arr(lr.item_ids).map((x) => s(x)).filter(Boolean),
          critique: lr.critique ? normalizeCritique(lr.critique) : null,
        }
      })
    : localMatch.looks

  const styleCards = arr(r.style_cards).length
    ? arr(r.style_cards).map((c) => {
        const cr = rec(c)
        return { title: s(cr.title, '风格路线'), desc: s(cr.desc ?? cr.summary) }
      })
    : localMatch.style_cards

  const palette = arr(r.palette).length
    ? arr(r.palette).map((c) => {
        const cr = rec(c)
        return { name: s(cr.name, '色'), hex: s(cr.hex, '#8A857C'), ratio: n(cr.ratio, 0.25) }
      })
    : localMatch.palette

  const featRaw = r.featured_critique ?? looks[0]?.critique
  return {
    archetype_id: id,
    label: s(r.label ?? r.name, localMatch.label),
    height_cm: n(r.height_cm, localMatch.height_cm),
    weight_kg: n(r.weight_kg, localMatch.weight_kg),
    tagline: s(r.tagline, localMatch.tagline),
    summary: s(r.summary ?? r.bio, localMatch.summary),
    palette,
    style_cards: styleCards,
    items: items.length ? items : localMatch.items,
    looks,
    featured_critique: featRaw ? normalizeCritique(featRaw) : localMatch.featured_critique,
  }
}

export const useCriticStore = defineStore('critic', () => {
  const ui = useUiStore()

  /* ── public demo sandbox state ── */
  const archetypes = ref<DemoArchetype[]>(LOCAL_DEMO_ARCHETYPES)
  const demoLoaded = ref(false)
  const activeArchetypeId = ref<ArchetypeId>('broad_athletic')
  const demoSelectedIds = ref<string[]>([...LOCAL_DEMO_ARCHETYPES[0].looks[0].item_ids])
  const styleCard = ref<StyleCard | null>(loadSavedStyleCard())
  const onboardingLoading = ref(false)

  /* ── visual critic state ── */
  const result = ref<CritiqueResult | null>(LOCAL_DEMO_ARCHETYPES[0].featured_critique)
  const shareResult = ref<CritiqueResult | null>(null)
  const shareLoading = ref(false)
  const shareError = ref('')
  const fixOptions = ref<FixOption[]>([])
  const reviewing = ref(false)
  const fixing = ref(false)
  const useVlm = ref(true)
  const tryonBase64 = ref<string | null>(null)
  const tryonPreview = ref<string | null>(null)

  const activeArchetype = computed(
    () => archetypes.value.find((a) => a.archetype_id === activeArchetypeId.value) ?? archetypes.value[0],
  )

  const demoItemLookup = computed(() => {
    const map = new Map<string, Item>()
    archetypes.value.forEach((a) => a.items.forEach((it) => map.set(it.id, it)))
    return map
  })

  const demoItemById = (id: string) => demoItemLookup.value.get(id)

  const demoPlacements = computed<Placement[]>(() => {
    const items = demoSelectedIds.value.map((id) => demoItemById(id)).filter((x): x is Item => !!x)
    return autoDemoPlacements(items)
  })

  async function loadDemo(preferredArchetype?: string | null) {
    try {
      const raw = await demoApi.archetypes()
      const list = Array.isArray(raw) ? raw : arr(rec(raw).archetypes)
      if (list.length) {
        archetypes.value = list.map((x, i) => normalizeArchetype(x, i))
      }
      demoLoaded.value = true
    } catch {
      // Keep local zero-leak SVG sandbox
      demoLoaded.value = true
    }
    const target = preferredArchetype && archetypes.value.some((a) => a.archetype_id === preferredArchetype)
      ? preferredArchetype
      : activeArchetypeId.value
    selectArchetype(target)
  }

  function selectArchetype(id: ArchetypeId) {
    activeArchetypeId.value = id
    const arch = archetypes.value.find((a) => a.archetype_id === id) ?? archetypes.value[0]
    if (!arch) return
    const firstLook = arch.looks[0]
    demoSelectedIds.value = firstLook ? [...firstLook.item_ids] : arch.items.slice(0, 4).map((i) => i.id)
    if (arch.featured_critique) result.value = arch.featured_critique
    fixOptions.value = []
  }

  function selectDemoLook(lookIds: string[], critique?: CritiqueResult | null) {
    demoSelectedIds.value = [...lookIds]
    if (critique) result.value = critique
    else runDemoCritique()
  }

  function toggleDemoItem(id: string) {
    if (demoSelectedIds.value.includes(id)) {
      demoSelectedIds.value = demoSelectedIds.value.filter((x) => x !== id)
    } else {
      demoSelectedIds.value = [...demoSelectedIds.value, id]
    }
  }

  async function runDemoCritique(weather?: Weather | null) {
    reviewing.value = true
    fixOptions.value = []
    try {
      const res = await demoApi.critique({
        archetype_id: activeArchetypeId.value,
        item_ids: demoSelectedIds.value,
        weather: weather ?? null,
        tryon_photo_base64: tryonBase64.value ?? undefined,
      })
      result.value = { ...res, item_ids: res.item_ids?.length ? res.item_ids : [...demoSelectedIds.value] }
    } catch {
      result.value = buildLocalDemoCritique(activeArchetypeId.value, demoSelectedIds.value)
    } finally {
      reviewing.value = false
    }
    return result.value
  }

  async function submitOnboarding(input: OnboardingInput): Promise<StyleCard> {
    onboardingLoading.value = true
    try {
      const card = await demoApi.onboarding(input)
      styleCard.value = card
      localStorage.setItem(STYLE_CARD_KEY, JSON.stringify(card))
      selectArchetype(card.archetype_id)
      if (card.featured_critique) result.value = card.featured_critique
      return card
    } catch {
      const card = buildLocalStyleCard(input)
      styleCard.value = card
      localStorage.setItem(STYLE_CARD_KEY, JSON.stringify(card))
      selectArchetype(card.archetype_id)
      return card
    } finally {
      onboardingLoading.value = false
    }
  }

  async function reviewPrivate(params: {
    item_ids: string[]
    weather?: Weather | null
    occasion?: string
    locked_item_ids?: string[]
  }) {
    if (!params.item_ids.length && !tryonBase64.value) {
      ui.toast('请先在画布放上单品，或上传一张镜前试穿照', 'error')
      return null
    }
    reviewing.value = true
    fixOptions.value = []
    try {
      const res = await criticApi.review({
        item_ids: params.item_ids,
        weather: params.weather ?? null,
        occasion: params.occasion,
        allow_wishlist: true,
        use_vlm: useVlm.value,
        locked_item_ids: params.locked_item_ids,
        tryon_photo_base64: tryonBase64.value ?? undefined,
      })
      result.value = { ...res, item_ids: res.item_ids?.length ? res.item_ids : [...params.item_ids] }
      return result.value
    } catch (e) {
      ui.toast((e as Error).message || '视觉验收失败', 'error')
      return null
    } finally {
      reviewing.value = false
    }
  }

  async function fetchRepairs(params: {
    item_ids: string[]
    weather?: Weather | null
    locked_item_ids?: string[]
    allow_wishlist?: boolean
  }) {
    if (!params.item_ids.length) return []
    fixing.value = true
    try {
      const opts = await criticApi.fix(params)
      fixOptions.value = opts
      if (!opts.length) ui.toast('当前搭配已接近局部最优，暂无更高分单件替换')
      return opts
    } catch (e) {
      ui.toast((e as Error).message || '获取替换方案失败', 'error')
      return []
    } finally {
      fixing.value = false
    }
  }

  function applyAfterToDemo() {
    if (!result.value?.after) return
    const nextIds = result.value.after.item_ids.length ? result.value.after.item_ids : demoSelectedIds.value
    demoSelectedIds.value = [...nextIds]
    const promoted = promoteAfter(result.value)
    if (promoted) result.value = promoted
    ui.toast('已应用专家修改方案', 'success')
  }

  async function loadShareCritique(id: string) {
    shareLoading.value = true
    shareError.value = ''
    try {
      shareResult.value = await demoApi.lookup(id)
    } catch {
      const localMatch = LOCAL_DEMO_ARCHETYPES.map((a) => a.featured_critique).find((c) => c?.critique_id === id)
      if (localMatch) shareResult.value = localMatch
      else shareError.value = '未找到这条验收记录，可能已过期或来自离线演示。'
    } finally {
      shareLoading.value = false
    }
  }

  function setTryonPhoto(dataUrl: string | null) {
    tryonPreview.value = dataUrl
    tryonBase64.value = dataUrl
  }

  return {
    archetypes,
    demoLoaded,
    activeArchetypeId,
    activeArchetype,
    demoSelectedIds,
    demoPlacements,
    demoItemById,
    styleCard,
    onboardingLoading,
    result,
    shareResult,
    shareLoading,
    shareError,
    fixOptions,
    reviewing,
    fixing,
    useVlm,
    tryonBase64,
    tryonPreview,
    loadDemo,
    selectArchetype,
    selectDemoLook,
    toggleDemoItem,
    runDemoCritique,
    submitOnboarding,
    reviewPrivate,
    fetchRepairs,
    applyAfterToDemo,
    loadShareCritique,
    setTryonPhoto,
  }
})
