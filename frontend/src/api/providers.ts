import type { LlmProvider } from '@/types'

/**
 * Built-in 国模 presets — used as instant brand chips and as a fallback
 * when the backend `/api/llm/providers` is unavailable or incomplete.
 * All endpoints are OpenAI-compatible `/chat/completions` bases.
 */
export const BUILTIN_PROVIDERS: LlmProvider[] = [
  {
    id: 'deepseek',
    name: 'DeepSeek',
    slots: ['chat'],
    base_url: 'https://api.deepseek.com/v1',
    models: ['deepseek-chat', 'deepseek-reasoner'],
    default_model: 'deepseek-chat',
    docs_url: 'https://platform.deepseek.com/api_keys',
    key_hint: 'sk-…',
  },
  {
    id: 'qwen',
    name: '通义千问',
    slots: ['chat', 'vision'],
    base_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
    models: ['qwen-max', 'qwen-plus', 'qwen-turbo', 'qwen-vl-max', 'qwen-vl-plus'],
    default_model: 'qwen-max',
    docs_url: 'https://bailian.console.aliyun.com/',
    key_hint: 'sk-…',
  },
  {
    id: 'doubao',
    name: '豆包',
    slots: ['chat', 'vision', 'tryon'],
    base_url: 'https://ark.cn-beijing.volces.com/api/v3',
    models: ['doubao-1.5-pro-32k', 'doubao-1.5-vision-pro', 'doubao-seedream-3.0'],
    default_model: 'doubao-1.5-pro-32k',
    docs_url: 'https://console.volcengine.com/ark',
    key_hint: '方舟 API Key',
  },
  {
    id: 'zhipu',
    name: '智谱 GLM',
    slots: ['chat', 'vision'],
    base_url: 'https://open.bigmodel.cn/api/paas/v4',
    models: ['glm-4-plus', 'glm-4-air', 'glm-4.5v', 'glm-4v-plus'],
    default_model: 'glm-4-plus',
    docs_url: 'https://open.bigmodel.cn/usercenter/apikeys',
    key_hint: 'xxxx.xxxx',
  },
  {
    id: 'moonshot',
    name: 'Kimi',
    slots: ['chat', 'vision'],
    base_url: 'https://api.moonshot.cn/v1',
    models: ['kimi-latest', 'moonshot-v1-32k', 'moonshot-v1-8k-vision-preview'],
    default_model: 'kimi-latest',
    docs_url: 'https://platform.moonshot.cn/console/api-keys',
    key_hint: 'sk-…',
  },
  {
    id: 'kling',
    name: '可灵 Kolors',
    slots: ['tryon'],
    base_url: 'https://api.klingai.com/v1',
    models: ['kolors-virtual-try-on-v1-5'],
    default_model: 'kolors-virtual-try-on-v1-5',
    docs_url: 'https://klingai.com/',
    key_hint: 'AccessKey',
  },
  {
    id: 'custom',
    name: '自定义',
    slots: ['chat', 'vision', 'tryon'],
    base_url: '',
    models: [],
    key_hint: 'OpenAI 兼容 Key',
  },
]

/** Slot-specific default model when a chip is clicked. */
export function preferredModel(p: LlmProvider, slot: 'chat' | 'vision' | 'tryon'): string {
  if (slot === 'chat' && p.chat_models?.length) return p.chat_models[0]
  if (slot === 'vision' && p.vision_models?.length) return p.vision_models[0]
  const vision = p.models.find((m) => /vl|vision|4v|4\.5v/i.test(m))
  const tryon = p.models.find((m) => /try|seedream|kolors/i.test(m))
  if (slot === 'vision' && vision) return vision
  if (slot === 'tryon' && tryon) return tryon
  if (slot === 'chat') {
    const chat = p.models.find((m) => !/vl|vision|4v|4\.5v|try|seedream|kolors/i.test(m))
    if (chat) return chat
  }
  return p.default_model ?? p.models[0] ?? ''
}

export function modelsForSlot(p: LlmProvider, slot: 'chat' | 'vision' | 'tryon'): string[] {
  if (slot === 'chat' && p.chat_models?.length) return p.chat_models
  if (slot === 'vision' && p.vision_models?.length) return p.vision_models
  const isVision = (m: string) => /vl|vision|4v|4\.5v/i.test(m)
  const isTry = (m: string) => /try|seedream|kolors/i.test(m)
  const filtered = p.models.filter((m) =>
    slot === 'vision' ? isVision(m) : slot === 'tryon' ? isTry(m) : !isVision(m) && !isTry(m),
  )
  return filtered.length ? filtered : p.models
}
