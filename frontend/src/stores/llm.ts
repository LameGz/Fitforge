import { defineStore } from 'pinia'
import { computed, reactive, ref } from 'vue'
import { llmApi, type SlotDraft } from '@/api/llm'
import { modelsForSlot, preferredModel } from '@/api/providers'
import type { ChatMessage, LlmConfigState, LlmProvider, LlmSlot, LlmTestResult, OpenApiGuide } from '@/types'
import { uid } from '@/utils/catalog'
import { useStudioStore } from './studio'
import { useUiStore } from './ui'

const CHAT_KEY = 'sc.chat.v1'

export const QUICK_PROMPTS = [
  '按今天天气给 RUA 深棕配三层叠穿',
  '用全黑 + 一个吸睛色搭一套约会',
  '帮我评估白牛之后最该买哪双鞋',
]

function loadChat(): ChatMessage[] {
  try {
    const raw = localStorage.getItem(CHAT_KEY)
    const list = raw ? (JSON.parse(raw) as ChatMessage[]) : []
    return list.filter((m) => !m.pending).slice(-40)
  } catch {
    return []
  }
}

export const useLlmStore = defineStore('llm', () => {
  const ui = useUiStore()
  const providers = ref<LlmProvider[]>([])
  const config = ref<LlmConfigState>({ chat: {}, vision: {}, tryon: {} })
  const remote = ref(false)
  const loaded = ref(false)
  const drafts = reactive<Record<LlmSlot, SlotDraft>>({
    chat: { provider: '', base_url: '', model: '', api_key: '' },
    vision: { provider: '', base_url: '', model: '', api_key: '' },
    tryon: { provider: '', base_url: '', model: '', api_key: '' },
  })
  const testing = reactive<Record<LlmSlot, boolean>>({ chat: false, vision: false, tryon: false })
  const saving = reactive<Record<LlmSlot, boolean>>({ chat: false, vision: false, tryon: false })
  const tests = reactive<Record<LlmSlot, LlmTestResult | null>>({ chat: null, vision: null, tryon: null })
  const guide = ref<OpenApiGuide | null>(null)

  const messages = ref<ChatMessage[]>(loadChat())
  const sending = ref(false)

  const ready = computed(() => ({
    chat: Boolean(config.value.chat.has_api_key),
    vision: Boolean(config.value.vision.has_api_key),
    tryon: Boolean(config.value.tryon.has_api_key),
  }))

  const providersFor = (slot: LlmSlot) => providers.value.filter((p) => p.slots.includes(slot))
  const providerById = (id: string) => providers.value.find((p) => p.id === id)
  const modelOptions = (slot: LlmSlot) => {
    const p = providerById(drafts[slot].provider)
    return p ? modelsForSlot(p, slot) : []
  }

  async function load(force = false) {
    if (loaded.value && !force) return
    const res = await llmApi.providers()
    providers.value = res.providers
    config.value = res.config
    remote.value = res.remote
    loaded.value = true
    ;(['chat', 'vision', 'tryon'] as LlmSlot[]).forEach((slot) => {
      const c = res.config[slot]
      drafts[slot].provider = c.provider ?? ''
      drafts[slot].base_url = c.base_url ?? ''
      drafts[slot].model = c.model ?? ''
      drafts[slot].api_key = ''
    })
  }

  function pickProvider(slot: LlmSlot, id: string) {
    const p = providerById(id)
    if (!p) return
    drafts[slot].provider = p.id
    if (p.base_url) drafts[slot].base_url = p.base_url
    drafts[slot].model = preferredModel(p, slot)
    tests[slot] = null
  }

  async function test(slot: LlmSlot) {
    testing[slot] = true
    tests[slot] = null
    try {
      tests[slot] = await llmApi.test(slot, drafts[slot])
    } finally {
      testing[slot] = false
    }
  }

  async function save(slot: LlmSlot, clearKey = false) {
    saving[slot] = true
    try {
      await llmApi.saveSlot(slot, drafts[slot], clearKey)
      ui.toast(clearKey ? '已清除密钥' : '国模配置已保存', 'success')
      await load(true)
      useStudioStore().refreshHealth()
    } catch (e) {
      ui.toast((e as Error).message, 'error')
    } finally {
      saving[slot] = false
    }
  }

  async function saveExternalKey(key: string | null) {
    try {
      await llmApi.saveExternalKey(key)
      ui.toast(key === null ? '已关闭外部接口鉴权' : '外部接口密钥已启用', 'success')
      await load(true)
      await loadGuide()
    } catch (e) {
      ui.toast((e as Error).message, 'error')
    }
  }

  async function loadGuide() {
    const studio = useStudioStore()
    guide.value = await llmApi.openapiGuide(studio.health?.lan_urls ?? [])
  }

  function persist() {
    try {
      localStorage.setItem(CHAT_KEY, JSON.stringify(messages.value.filter((m) => !m.pending).slice(-40)))
    } catch {
      /* quota */
    }
  }

  async function send(text: string) {
    const content = text.trim()
    if (!content || sending.value) return
    const studio = useStudioStore()
    const history = messages.value
      .filter((m) => !m.pending && !m.error && m.role !== 'system')
      .slice(-12)
      .map((m) => ({ role: m.role, content: m.content }))
    messages.value.push({ id: uid('u'), role: 'user', content })
    const pending: ChatMessage = { id: uid('a'), role: 'assistant', content: '', pending: true }
    messages.value.push(pending)
    sending.value = true
    try {
      const res = await llmApi.stylistChat({
        message: content,
        history,
        weather: studio.weather,
        canvas_item_ids: studio.placed.map((p) => p.item_id),
        include_wishlist: studio.includeWishlist,
      })
      const idx = messages.value.findIndex((m) => m.id === pending.id)
      const reply: ChatMessage = {
        id: pending.id,
        role: 'assistant',
        content:
          res.reply ||
          (res.configured ? '国模没有返回内容，请稍后再试。' : '尚未配置穿搭对话国模，请先到「国模 API」填入 Key。'),
        recommended_item_ids: res.recommended_item_ids,
        canvas_items: res.canvas_items,
        evaluation: res.evaluation,
        wear_notes: res.wear_notes,
        look_title: res.outfit_title,
        meta: { provider: res.provider, model: res.model, latency_ms: res.latency_ms },
        error: !res.ok || !res.configured,
      }
      if (idx >= 0) messages.value.splice(idx, 1, reply)
    } catch (e) {
      const idx = messages.value.findIndex((m) => m.id === pending.id)
      if (idx >= 0)
        messages.value.splice(idx, 1, { id: pending.id, role: 'assistant', content: (e as Error).message, error: true })
    } finally {
      sending.value = false
      persist()
    }
  }

  function clearChat() {
    messages.value = []
    persist()
  }

  return {
    providers, config, remote, loaded, drafts, testing, saving, tests, guide, messages, sending, ready,
    providersFor, providerById, modelOptions, load, pickProvider, test, save, saveExternalKey, loadGuide,
    send, clearChat,
  }
})
