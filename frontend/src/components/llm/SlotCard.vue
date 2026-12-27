<script setup lang="ts">
import { computed, ref } from 'vue'
import { Eye, EyeOff, Loader2, PlugZap, Save, CircleCheck, CircleX, ExternalLink } from 'lucide-vue-next'
import { useLlmStore } from '@/stores/llm'
import type { LlmSlot } from '@/types'

const props = defineProps<{ kind: LlmSlot; index: string; title: string; en: string; desc: string; optional?: boolean }>()
const llm = useLlmStore()
const showKey = ref(false)

const cfg = computed(() => llm.config[props.kind])
const draft = computed(() => llm.drafts[props.kind])
const chips = computed(() => llm.providersFor(props.kind))
const current = computed(() => llm.providerById(draft.value.provider))
const models = computed(() => llm.modelOptions(props.kind))
const test = computed(() => llm.tests[props.kind])
const listId = computed(() => `models-${props.kind}`)
const canTest = computed(
  () => !!draft.value.base_url && !!draft.value.model && (!!draft.value.api_key || cfg.value.has_api_key || current.value?.allow_empty_key),
)
</script>

<template>
  <article class="slot card" :class="{ ready: cfg.has_api_key }">
    <header class="s-head">
      <span class="idx serif">{{ index }}</span>
      <div class="s-titles">
        <h3 class="s-title">{{ title }}</h3>
        <span class="s-en">{{ en }}</span>
      </div>
      <span v-if="cfg.has_api_key" class="badge ok">已接入</span>
      <span v-else class="badge">{{ optional ? '可选' : '未配置' }}</span>
    </header>
    <p class="s-desc">{{ desc }}</p>

    <div class="brands">
      <button
        v-for="p in chips"
        :key="p.id"
        class="brand"
        :class="{ on: draft.provider === p.id }"
        @click="llm.pickProvider(kind, p.id)"
      >
        {{ p.name }}
      </button>
    </div>

    <div class="fields">
      <div class="field">
        <label>Base URL</label>
        <input v-model="draft.base_url" class="input num" placeholder="https://…/v1" spellcheck="false" />
      </div>
      <div class="field">
        <label>模型</label>
        <input v-model="draft.model" class="input num" :list="listId" placeholder="选择或输入模型名" spellcheck="false" />
        <datalist :id="listId">
          <option v-for="m in models" :key="m" :value="m" />
        </datalist>
        <div v-if="models.length" class="model-chips">
          <button v-for="m in models.slice(0, 5)" :key="m" class="mchip num" :class="{ on: draft.model === m }" @click="draft.model = m">
            {{ m }}
          </button>
        </div>
      </div>
      <div class="field">
        <label>
          API Key
          <a v-if="current?.docs_url" class="get-key" :href="current.docs_url" target="_blank" rel="noopener">
            获取 Key <ExternalLink :size="10" :stroke-width="1.5" />
          </a>
        </label>
        <div class="key-wrap">
          <input
            v-model="draft.api_key"
            class="input num"
            :type="showKey ? 'text' : 'password'"
            :placeholder="cfg.has_api_key ? `已保存 ${cfg.api_key_masked ?? '••••••'} · 留空则保持` : current?.key_hint ?? '粘贴 API Key'"
            autocomplete="off"
            spellcheck="false"
          />
          <button class="icon-btn eye" :aria-label="showKey ? '隐藏' : '显示'" @click="showKey = !showKey">
            <EyeOff v-if="showKey" :size="15" :stroke-width="1.5" />
            <Eye v-else :size="15" :stroke-width="1.5" />
          </button>
        </div>
      </div>
    </div>

    <p v-if="current?.note" class="note">{{ current.note }}</p>

    <Transition name="fade">
      <div v-if="test" class="test" :class="{ ok: test.ok }">
        <CircleCheck v-if="test.ok" :size="15" :stroke-width="1.5" />
        <CircleX v-else :size="15" :stroke-width="1.5" />
        <div class="t-body">
          <div class="t-head">
            <span>{{ test.ok ? '连通成功' : '连接失败' }}</span>
            <span v-if="test.latency_ms !== undefined" class="num lat">{{ test.latency_ms }} ms</span>
          </div>
          <p v-if="test.ok && test.reply" class="t-reply">「{{ test.reply.slice(0, 120) }}」</p>
          <p v-if="!test.ok && test.error" class="t-reply">{{ test.error.slice(0, 200) }}</p>
        </div>
      </div>
    </Transition>

    <footer class="s-foot">
      <button v-if="cfg.has_api_key" class="btn btn-ghost btn-sm clear" :disabled="llm.saving[kind]" @click="llm.save(kind, true)">
        清除密钥
      </button>
      <span class="grow" />
      <button class="btn btn-line btn-sm" :disabled="!canTest || llm.testing[kind]" @click="llm.test(kind)">
        <Loader2 v-if="llm.testing[kind]" :size="13" class="spin" />
        <PlugZap v-else :size="13" :stroke-width="1.5" />测试连通
      </button>
      <button class="btn btn-ink btn-sm" :disabled="!draft.base_url || llm.saving[kind]" @click="llm.save(kind)">
        <Loader2 v-if="llm.saving[kind]" :size="13" class="spin" />
        <Save v-else :size="13" :stroke-width="1.5" />保存配置
      </button>
    </footer>
  </article>
</template>

<style scoped>
.slot {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 18px;
  transition: border-color 0.25s var(--ease), box-shadow 0.25s var(--ease);
}
.slot.ready {
  border-color: rgba(77, 107, 79, 0.28);
}
.s-head {
  display: flex;
  align-items: center;
  gap: 10px;
}
.idx {
  display: grid;
  place-items: center;
  flex: none;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: var(--ink);
  color: var(--paper);
  font-size: 15px;
  font-weight: 600;
}
.s-titles {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.s-title {
  margin: 0;
  font-size: 14.5px;
  font-weight: 600;
}
.s-en {
  font-family: var(--serif);
  font-style: italic;
  font-size: 13px;
  color: var(--ink-3);
}
.s-desc {
  margin: 0;
  font-size: 12px;
  color: var(--ink-3);
  line-height: 1.55;
}
.brands {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.brand {
  height: 30px;
  padding: 0 13px;
  border-radius: 999px;
  border: 1px solid var(--line-2);
  background: var(--paper);
  font-size: 12.5px;
  font-weight: 500;
  transition: all 0.18s var(--ease);
}
.brand:hover {
  border-color: var(--ink);
}
.brand.on {
  background: var(--ink);
  border-color: var(--ink);
  color: var(--paper);
  box-shadow: 0 6px 14px -8px rgba(20, 19, 18, 0.6);
}
.fields {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.field > label {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.get-key {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  font-weight: 500;
  letter-spacing: 0;
  color: var(--gold);
  text-decoration: none;
}
.model-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.mchip {
  height: 22px;
  padding: 0 8px;
  border-radius: 6px;
  font-size: 10.5px;
  color: var(--ink-3);
  background: rgba(20, 19, 18, 0.04);
}
.mchip.on {
  color: var(--cocoa);
  background: var(--gold-soft);
}
.key-wrap {
  position: relative;
}
.key-wrap .input {
  padding-right: 40px;
}
.eye {
  position: absolute;
  right: 2px;
  top: 2px;
}
.note {
  margin: 0;
  font-size: 11.5px;
  color: var(--ink-3);
  padding: 8px 10px;
  border-radius: var(--r-sm);
  background: var(--paper);
}
.test {
  display: flex;
  gap: 9px;
  padding: 10px 12px;
  border-radius: var(--r-md);
  background: var(--warn-soft);
  color: var(--warn);
}
.test.ok {
  background: var(--ok-soft);
  color: var(--ok);
}
.test svg {
  flex: none;
  margin-top: 2px;
}
.t-body {
  flex: 1;
  min-width: 0;
}
.t-head {
  display: flex;
  justify-content: space-between;
  font-size: 12.5px;
  font-weight: 600;
}
.lat {
  font-weight: 500;
}
.t-reply {
  margin: 3px 0 0;
  font-size: 11.5px;
  line-height: 1.5;
  color: var(--ink-2);
  word-break: break-all;
}
.s-foot {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: auto;
  padding-top: 4px;
}
.grow {
  flex: 1;
}
.clear {
  color: var(--warn);
}
</style>
