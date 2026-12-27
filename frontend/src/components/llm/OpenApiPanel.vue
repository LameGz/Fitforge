<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { Copy, Check, BookOpen, Smartphone, Monitor, KeyRound } from 'lucide-vue-next'
import ToggleSwitch from '@/components/common/ToggleSwitch.vue'
import { useLlmStore } from '@/stores/llm'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'
import { copyText } from '@/utils/catalog'

const llm = useLlmStore()
const studio = useStudioStore()
const ui = useUiStore()
const tab = ref<'curl' | 'python' | 'node'>('curl')
const copied = ref('')
const keyInput = ref('')

const guide = computed(() => llm.guide)
const authOn = ref(false)
watch(
  () => llm.config.external_api_key_enabled ?? llm.config.has_external_api_key,
  (v) => (authOn.value = Boolean(v)),
  { immediate: true },
)
watch(authOn, (on) => {
  const enabled = Boolean(llm.config.external_api_key_enabled ?? llm.config.has_external_api_key)
  if (!on && enabled) llm.saveExternalKey(null)
})

async function copy(text: string, key: string) {
  if (await copyText(text)) {
    copied.value = key
    ui.toast('已复制')
    setTimeout(() => copied.value === key && (copied.value = ''), 1600)
  }
}

function genKey() {
  const bytes = crypto.getRandomValues(new Uint8Array(18))
  keyInput.value = 'sc_' + Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
}
async function saveKey() {
  if (!keyInput.value.trim()) return
  await llm.saveExternalKey(keyInput.value.trim())
  copy(keyInput.value.trim(), 'key')
  keyInput.value = ''
}

onMounted(async () => {
  if (!studio.health) await studio.refreshHealth()
  llm.loadGuide()
})
</script>

<template>
  <section class="open card">
    <header class="o-head">
      <div>
        <span class="eyebrow">Open API</span>
        <h3 class="h-section">开放外部接口 · 接你自己的国模 / Agent</h3>
        <p class="muted sub">Codex、Muse、Dify、Coze 或任意 Agent 都可以通过 HTTP 直接读衣橱、生成搭配与评分。</p>
      </div>
      <a v-if="guide" class="btn btn-line btn-sm" :href="guide.docs_url.replace(/^https?:\/\/[^/]+/, '')" target="_blank" rel="noopener">
        <BookOpen :size="13" :stroke-width="1.5" />Swagger /docs
      </a>
    </header>

    <div class="grid">
      <div class="col">
        <div class="addr">
          <Monitor :size="14" :stroke-width="1.5" />
          <span class="a-lbl">本机</span>
          <code class="num">{{ guide?.local_url ?? '…' }}</code>
          <button class="icon-btn" aria-label="复制" @click="guide && copy(guide.local_url, 'local')">
            <Check v-if="copied === 'local'" :size="14" :stroke-width="1.75" /><Copy v-else :size="14" :stroke-width="1.5" />
          </button>
        </div>
        <div v-for="u in guide?.lan_urls ?? []" :key="u" class="addr">
          <Smartphone :size="14" :stroke-width="1.5" />
          <span class="a-lbl">局域网</span>
          <code class="num">{{ u }}</code>
          <button class="icon-btn" aria-label="复制" @click="copy(u, u)">
            <Check v-if="copied === u" :size="14" :stroke-width="1.75" /><Copy v-else :size="14" :stroke-width="1.5" />
          </button>
        </div>
        <p v-if="guide && !guide.lan_urls.length" class="muted tiny">未检测到局域网地址（后端需以 0.0.0.0 监听）</p>

        <div class="auth">
          <ToggleSwitch v-model="authOn" label="外部调用需 Bearer Token" hint="开启后，局域网/外部请求需携带 Authorization 头" />
          <div v-if="authOn" class="key-row">
            <span v-if="llm.config.external_api_key_masked" class="badge ok num">当前 {{ llm.config.external_api_key_masked }}</span>
            <div class="kin">
              <input v-model="keyInput" class="input num" placeholder="设置新密钥" spellcheck="false" />
              <button class="btn btn-ghost btn-sm" @click="genKey"><KeyRound :size="13" :stroke-width="1.5" />生成</button>
              <button class="btn btn-ink btn-sm" :disabled="!keyInput.trim()" @click="saveKey">启用</button>
            </div>
          </div>
        </div>

        <ul class="eps">
          <li v-for="e in guide?.endpoints ?? []" :key="e.method + e.path">
            <span class="m num" :class="e.method.toLowerCase()">{{ e.method }}</span>
            <code class="num">{{ e.path }}</code>
            <span class="d">{{ e.desc }}</span>
          </li>
        </ul>
      </div>

      <div class="col code-col">
        <div class="tabs">
          <button v-for="t in (['curl', 'python', 'node'] as const)" :key="t" :class="{ on: tab === t }" @click="tab = t">
            {{ t === 'curl' ? 'cURL' : t === 'python' ? 'Python' : 'Node.js' }}
          </button>
          <span class="grow" />
          <button class="cp" @click="guide && copy(guide.examples[tab], 'code')">
            <Check v-if="copied === 'code'" :size="13" :stroke-width="1.75" /><Copy v-else :size="13" :stroke-width="1.5" />
            {{ copied === 'code' ? '已复制' : '复制' }}
          </button>
        </div>
        <pre class="code num"><code>{{ guide?.examples[tab] ?? '' }}</code></pre>
      </div>
    </div>
  </section>
</template>

<style scoped>
.open {
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.o-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
}
.o-head h3 {
  margin-top: 4px;
}
.sub {
  margin: 4px 0 0;
  font-size: 12.5px;
}
.grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.15fr);
  gap: 18px;
}
@media (max-width: 980px) {
  .grid {
    grid-template-columns: 1fr;
  }
}
.col {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
}
.addr {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 4px 4px 12px;
  border-radius: var(--r-sm);
  background: var(--paper);
  border: 1px solid var(--line);
  color: var(--ink-3);
}
.a-lbl {
  font-size: 11px;
  flex: none;
}
.addr code {
  flex: 1;
  min-width: 0;
  font-size: 12px;
  color: var(--ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.tiny {
  font-size: 11px;
  margin: 0;
}
.auth {
  margin-top: 6px;
  padding: 10px 12px;
  border-radius: var(--r-md);
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.key-row {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.key-row .badge {
  align-self: flex-start;
}
.kin {
  display: flex;
  gap: 6px;
  align-items: center;
}
.kin .input {
  height: 32px;
  font-size: 12px;
}
.eps {
  list-style: none;
  margin: 6px 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
}
.eps li {
  display: grid;
  grid-template-columns: 44px auto 1fr;
  align-items: baseline;
  gap: 8px;
  padding: 6px 0;
  border-bottom: 1px solid var(--line);
  font-size: 11.5px;
}
.eps li:last-child {
  border-bottom: 0;
}
.m {
  font-size: 10px;
  font-weight: 600;
  color: var(--ok);
}
.m.post {
  color: var(--cocoa);
}
.m.put,
.m.patch {
  color: var(--gold);
}
.eps code {
  font-size: 11.5px;
  white-space: nowrap;
}
.eps .d {
  color: var(--ink-3);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.code-col {
  gap: 0;
  border-radius: var(--r-md);
  overflow: hidden;
  background: #1a1917;
  border: 1px solid #1a1917;
}
.tabs {
  display: flex;
  align-items: center;
  gap: 2px;
  padding: 6px 6px 0;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}
.tabs button {
  height: 30px;
  padding: 0 12px;
  font-size: 12px;
  color: rgba(246, 244, 239, 0.5);
  border-bottom: 1.5px solid transparent;
  transition: color 0.18s;
}
.tabs button.on {
  color: var(--paper);
  border-bottom-color: var(--gold);
}
.grow {
  flex: 1;
}
.tabs .cp {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  border: 0;
  color: rgba(246, 244, 239, 0.7);
}
.code {
  margin: 0;
  padding: 14px 16px;
  min-height: 220px;
  overflow: auto;
  font-size: 11.5px;
  line-height: 1.7;
  color: #e9e4da;
  white-space: pre;
}
</style>
