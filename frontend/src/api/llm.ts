/* ──────────────────────────────────────────────────────────────
 * 国模 LLM API — contract by Worker 2 (backend):
 *  GET  /api/llm/providers  → { presets[], providers{}, config{ chat, vision, tryon,
 *                               has_external_api_key, external_api_key_enabled, external_api_key_masked } }
 *  PUT  /api/llm/config     ← { chat?, vision?, tryon?, external_api_key?, clear_external_api_key? }
 *                               slot: { provider, base_url, model, api_key("" keeps old), clear_api_key? }
 *  POST /api/llm/test       ← { slot, override?: { provider, base_url, model, api_key } }
 *  POST /api/llm/stylist-chat → { ok, configured, provider, model, reply, recommended_item_ids,
 *                               canvas_items, evaluation, wear_notes, outfit_title, latency_ms }
 *  GET  /api/v1/openapi-guide
 * ────────────────────────────────────────────────────────────── */
import type {
  Evaluation,
  LlmConfigState,
  LlmProvider,
  LlmSlot,
  LlmSlotConfig,
  LlmTestResult,
  OpenApiGuide,
  Placement,
  Weather,
} from '@/types'
import { asRecord, json, request, str } from './client'
import { BUILTIN_PROVIDERS } from './providers'

const SLOTS: LlmSlot[] = ['chat', 'vision', 'tryon']
const strList = (v: unknown): string[] =>
  Array.isArray(v)
    ? v.map((m) => (typeof m === 'string' ? m : str(asRecord(m).id) || str(asRecord(m).name))).filter(Boolean)
    : []

function normalizePreset(raw: unknown): LlmProvider | null {
  const r = asRecord(raw)
  const id = str(r.id) || str(r.key)
  if (!id) return null
  const builtin = BUILTIN_PROVIDERS.find((p) => p.id === id)
  const chat = strList(r.chat_models)
  const vision = strList(r.vision_models)
  const legacy = strList(r.models)
  const tryon = strList(r.tryon_models)
  const supportsVision = Boolean(r.supports_vision ?? vision.length > 0)
  const slots = new Set<LlmSlot>()
  if (Array.isArray(r.slots)) (r.slots as LlmSlot[]).forEach((s) => SLOTS.includes(s) && slots.add(s))
  if (chat.length || legacy.length || !slots.size) slots.add('chat')
  if (supportsVision) slots.add('vision')
  if (tryon.length || r.supports_tryon) slots.add('tryon')
  builtin?.slots.forEach((s) => slots.add(s))
  const models = Array.from(new Set([...chat, ...vision, ...tryon, ...legacy]))
  return {
    id,
    name: str(r.name) || builtin?.name || id,
    slots: [...slots],
    base_url: str(r.base_url) || builtin?.base_url || '',
    models: models.length ? models : builtin?.models ?? [],
    chat_models: chat.length ? chat : undefined,
    vision_models: vision.length ? vision : undefined,
    supports_vision: supportsVision,
    allow_empty_key: Boolean(r.allow_empty_key),
    note: str(r.note) || undefined,
    default_model: chat[0] ?? legacy[0] ?? builtin?.default_model,
    docs_url: str(r.docs_url) || builtin?.docs_url,
    key_hint: str(r.key_hint) || builtin?.key_hint,
  }
}

function normalizeSlotConfig(raw: unknown): LlmSlotConfig {
  const r = asRecord(raw)
  const masked = str(r.api_key_masked) || str(r.masked_api_key) || str(r.key_masked)
  return {
    provider: str(r.provider) || undefined,
    base_url: str(r.base_url) || undefined,
    model: str(r.model) || undefined,
    has_api_key: Boolean(r.has_api_key ?? r.configured ?? masked),
    api_key_masked: masked || undefined,
    enabled: r.enabled === undefined ? undefined : Boolean(r.enabled),
  }
}

export interface SlotDraft {
  provider: string
  base_url: string
  model: string
  api_key: string
}

export interface StylistReply {
  ok: boolean
  configured: boolean
  reply: string
  recommended_item_ids: string[]
  canvas_items: Placement[]
  evaluation: Evaluation | null
  wear_notes: string[]
  outfit_title?: string
  provider?: string
  model?: string
  latency_ms?: number
}

export const llmApi = {
  async providers(): Promise<{ providers: LlmProvider[]; config: LlmConfigState; remote: boolean }> {
    const empty: LlmConfigState = { chat: {}, vision: {}, tryon: {} }
    try {
      const res = asRecord(await request<unknown>('/api/llm/providers'))
      const rawList: unknown[] = Array.isArray(res.presets)
        ? res.presets
        : Object.entries(asRecord(res.providers)).map(([id, v]) => ({ id, ...asRecord(v) }))
      const list = rawList.map(normalizePreset).filter((p): p is LlmProvider => !!p)
      // keep built-in brand chips (e.g. try-on vendors) that the backend didn't list
      BUILTIN_PROVIDERS.forEach((b) => {
        if (!list.some((p) => p.id === b.id)) list.push(b)
      })
      const cfg = asRecord(res.config)
      return {
        providers: list,
        remote: true,
        config: {
          chat: normalizeSlotConfig(cfg.chat),
          vision: normalizeSlotConfig(cfg.vision),
          tryon: normalizeSlotConfig(cfg.tryon),
          has_external_api_key: Boolean(cfg.has_external_api_key),
          external_api_key_enabled: Boolean(cfg.external_api_key_enabled),
          external_api_key_masked: str(cfg.external_api_key_masked) || undefined,
        },
      }
    } catch {
      return { providers: BUILTIN_PROVIDERS, config: empty, remote: false }
    }
  },

  /** Partial update of a single slot. Empty api_key keeps the stored key. */
  saveSlot(slot: LlmSlot, d: SlotDraft, clearKey = false) {
    const payload: Record<string, unknown> = {
      provider: d.provider,
      base_url: d.base_url.trim(),
      model: d.model.trim(),
      api_key: d.api_key.trim(),
    }
    if (clearKey) payload.clear_api_key = true
    return request<unknown>('/api/llm/config', { method: 'PUT', ...json({ [slot]: payload }) })
  },

  saveExternalKey(key: string | null) {
    const body = key === null ? { clear_external_api_key: true } : { external_api_key: key }
    return request<unknown>('/api/llm/config', { method: 'PUT', ...json(body) })
  },

  async test(slot: LlmSlot, d: SlotDraft): Promise<LlmTestResult> {
    const started = performance.now()
    const override: Record<string, string> = { provider: d.provider, base_url: d.base_url.trim(), model: d.model.trim() }
    if (d.api_key.trim()) override.api_key = d.api_key.trim()
    try {
      const raw = asRecord(await request<unknown>('/api/llm/test', { method: 'POST', ...json({ slot, override }) }))
      const latency = Number(raw.latency_ms ?? raw.latency ?? raw.elapsed_ms)
      return {
        ok: raw.ok !== false && !raw.error,
        latency_ms: Number.isFinite(latency) ? Math.round(latency) : Math.round(performance.now() - started),
        reply: str(raw.reply) || str(raw.preview) || str(raw.content) || str(raw.message),
        model: str(raw.model),
        error: str(raw.error) || str(raw.detail),
      }
    } catch (e) {
      return { ok: false, latency_ms: Math.round(performance.now() - started), error: (e as Error).message }
    }
  },

  async stylistChat(body: {
    message: string
    history: { role: string; content: string }[]
    weather: Weather | null
    canvas_item_ids: string[]
    include_wishlist: boolean
  }): Promise<StylistReply> {
    const started = performance.now()
    const raw = asRecord(
      await request<unknown>('/api/llm/stylist-chat', {
        method: 'POST',
        ...json({ ...body, messages: [...body.history, { role: 'user', content: body.message }] }),
      }),
    )
    const canvas = Array.isArray(raw.canvas_items) ? (raw.canvas_items as Placement[]) : []
    const ids = strList(raw.recommended_item_ids)
    const ev = raw.evaluation && typeof raw.evaluation === 'object' ? (raw.evaluation as Evaluation) : null
    return {
      ok: raw.ok !== false,
      configured: raw.configured !== false,
      reply: str(raw.reply) || str(raw.content) || str(raw.message),
      recommended_item_ids: ids.length ? ids : canvas.map((c) => c.item_id),
      canvas_items: canvas,
      evaluation: ev,
      wear_notes: strList(raw.wear_notes),
      outfit_title: str(raw.outfit_title) || undefined,
      provider: str(raw.provider) || undefined,
      model: str(raw.model) || undefined,
      latency_ms: Number(raw.latency_ms) || Math.round(performance.now() - started),
    }
  },

  async openapiGuide(lanUrls: string[]): Promise<OpenApiGuide> {
    const devPort = location.port === '5173' || location.port === '4173'
    const local = `${location.protocol}//${location.hostname === 'localhost' ? '127.0.0.1' : location.hostname}${
      devPort ? ':8765' : location.port ? `:${location.port}` : ''
    }`
    try {
      const raw = asRecord(await request<unknown>('/api/v1/openapi-guide'))
      const ex = asRecord(raw.examples ?? raw.snippets)
      const lan = strList(raw.lan_urls).length ? strList(raw.lan_urls) : lanUrls
      const localUrl = str(raw.local_url) || str(raw.base_url) || local
      const tokenEnabled = Boolean(raw.token_enabled ?? raw.auth_required ?? raw.external_api_key_enabled)
      const built = buildGuide(localUrl, lan, tokenEnabled)
      const endpoints = Array.isArray(raw.endpoints)
        ? (raw.endpoints as unknown[]).map((e) => {
            if (typeof e === 'string') {
              const [method, ...rest] = e.split(' ')
              return { method, path: rest.join(' '), desc: '' }
            }
            const r = asRecord(e)
            return { method: str(r.method, 'GET'), path: str(r.path), desc: str(r.desc) || str(r.description) || str(r.summary) }
          })
        : built.endpoints
      return {
        local_url: localUrl,
        lan_urls: lan,
        docs_url: str(raw.docs_url) || `${localUrl}/docs`,
        token_enabled: tokenEnabled,
        token_hint: str(raw.token_hint) || undefined,
        endpoints: endpoints.length ? endpoints : built.endpoints,
        examples: {
          curl: str(ex.curl) || built.examples.curl,
          python: str(ex.python) || built.examples.python,
          node: str(ex.node) || str(ex.nodejs) || str(ex.javascript) || built.examples.node,
        },
      }
    } catch {
      return buildGuide(local, lanUrls, false)
    }
  },
}

function buildGuide(local: string, lan: string[], token: boolean): OpenApiGuide {
  const base = lan[0] ?? local
  const auth = token ? ' \\\n  -H "Authorization: Bearer $STYLE_COMMANDER_KEY"' : ''
  const pyAuth = token ? ', "Authorization": f"Bearer {KEY}"' : ''
  const nodeAuth = token ? ', Authorization: `Bearer ${process.env.STYLE_COMMANDER_KEY}`' : ''
  return {
    local_url: local,
    lan_urls: lan,
    docs_url: `${local}/docs`,
    token_enabled: token,
    endpoints: [
      { method: 'GET', path: '/api/items', desc: '读取全部衣橱单品（抠图、色板、结构参数）' },
      { method: 'GET', path: '/api/wishlist', desc: '读取虚拟待购清单' },
      { method: 'POST', path: '/api/outfits/recommend', desc: '按场景 / 天气生成 A–D 四路搭配' },
      { method: 'POST', path: '/api/outfits/evaluate', desc: '任意单品组合的规则评分与诊断' },
      { method: 'POST', path: '/api/llm/stylist-chat', desc: '国模穿搭顾问对话，返回推荐单品与画布坐标' },
      { method: 'GET', path: '/api/weather?city=南通', desc: '实时天气与体感分层' },
    ],
    examples: {
      curl: `curl -X POST "${base}/api/outfits/recommend"${auth} \\\n  -H "Content-Type: application/json" \\\n  -d '{"occasion":"date","target_style":"clean_relaxed","include_wishlist":true,"need_bag":false}'`,
      python: `import requests\n\nBASE = "${base}"\nKEY = "<optional-external-api-key>"\n\nresp = requests.post(\n    f"{BASE}/api/llm/stylist-chat",\n    headers={"Content-Type": "application/json"${pyAuth}},\n    json={"message": "按今天天气给我配一套通勤", "history": []},\n    timeout=60,\n)\ndata = resp.json()\nprint(data["reply"])\nprint(data.get("recommended_item_ids"))`,
      node: `const BASE = "${base}";\n\nconst res = await fetch(\`\${BASE}/api/outfits/evaluate\`, {\n  method: "POST",\n  headers: { "Content-Type": "application/json"${nodeAuth} },\n  body: JSON.stringify({ item_ids: ["item_u23_brown_fur_jacket", "wish_ecru_jeans"] }),\n});\nconst report = await res.json();\nconsole.log(report.score, report.summary);`,
    },
  }
}
