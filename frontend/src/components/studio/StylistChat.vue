<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { ArrowUp, Loader2, LayoutGrid, Trash2, Settings2, CircleAlert } from 'lucide-vue-next'
import { QUICK_PROMPTS, useLlmStore } from '@/stores/llm'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'
import type { ChatMessage } from '@/types'
import { thumbOf } from '@/utils/catalog'
import { renderMarkdown } from '@/utils/markdown'

const props = withDefaults(defineProps<{ fullscreen?: boolean }>(), {})
const emit = defineEmits<{ loaded: []; configure: [] }>()

const llm = useLlmStore()
const studio = useStudioStore()
const ui = useUiStore()
const draft = ref('')
const scroller = ref<HTMLElement | null>(null)
const input = ref<HTMLTextAreaElement | null>(null)

const notConfigured = computed(() => llm.loaded && !llm.ready.chat && studio.health?.llm_ready?.chat !== true)

function lookItems(m: ChatMessage) {
  return (m.recommended_item_ids ?? []).map((id) => studio.itemById(id)).filter((i): i is NonNullable<typeof i> => !!i)
}

async function loadLook(m: ChatMessage) {
  const ok = await studio.loadIds(m.recommended_item_ids ?? [], m.look_title || '国模顾问 · 推荐造型', m.canvas_items)
  if (ok) {
    ui.toast('已载入 3:4 画布，实时评分中', 'success')
    emit('loaded')
  }
}

async function send(text = draft.value) {
  if (!text.trim()) return
  draft.value = ''
  autoGrow()
  await llm.send(text)
}

function onKey(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    send()
  }
}

function autoGrow() {
  const el = input.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 132)}px`
}

function scrollBottom(smooth = true) {
  nextTick(() => scroller.value?.scrollTo({ top: scroller.value.scrollHeight, behavior: smooth ? 'smooth' : 'auto' }))
}
watch(() => llm.messages.length, () => scrollBottom())
onMounted(() => {
  llm.load()
  scrollBottom(false)
})
</script>

<template>
  <div class="chat" :class="{ full: props.fullscreen }">
    <div class="quick">
      <button v-for="q in QUICK_PROMPTS" :key="q" class="q-chip" :disabled="llm.sending" @click="send(q)">{{ q }}</button>
    </div>

    <div ref="scroller" class="stream">
      <div v-if="notConfigured" class="cfg-hint">
        <CircleAlert :size="14" :stroke-width="1.5" />
        <span>尚未配置穿搭对话国模（DeepSeek / Qwen / 豆包 / GLM / Kimi）</span>
        <button class="btn btn-line btn-sm" @click="emit('configure')"><Settings2 :size="13" :stroke-width="1.5" />去配置</button>
      </div>

      <div v-if="!llm.messages.length" class="intro">
        <p class="serif lead">Your private stylist</p>
        <p class="muted">告诉我场合、天气或想试的单品。我会结合你的衣橱、待购清单与 182/84 体态档案给出整套搭配，并可一键放上画布评分。</p>
      </div>

      <template v-for="m in llm.messages" :key="m.id">
        <div v-if="m.role === 'user'" class="row user rise">
          <div class="bubble user-b">{{ m.content }}</div>
        </div>
        <div v-else class="row ai rise">
          <span class="avatar serif">S</span>
          <div class="ai-body">
            <div v-if="m.pending" class="bubble ai-b typing"><i /><i /><i /></div>
            <div v-else class="bubble ai-b md" :class="{ err: m.error }" v-html="renderMarkdown(m.content)" />

            <article v-if="lookItems(m).length" class="look">
              <header>
                <span class="eyebrow">Look Proposal</span>
                <span v-if="m.evaluation" class="num lk-score">{{ Math.round(m.evaluation.score) }}</span>
              </header>
              <p class="serif lk-title">{{ m.look_title || '国模推荐整套造型' }}</p>
              <div class="lk-thumbs">
                <span v-for="it in lookItems(m).slice(0, 6)" :key="it.id" class="lk-thumb" :class="{ wish: it.is_wishlist }">
                  <img :src="thumbOf(it)" :alt="it.name" loading="lazy" />
                </span>
              </div>
              <ul v-if="m.wear_notes?.length" class="lk-notes">
                <li v-for="(n, i) in m.wear_notes.slice(0, 3)" :key="i">{{ n }}</li>
              </ul>
              <button class="btn btn-ink btn-sm btn-block" @click="loadLook(m)">
                <LayoutGrid :size="13" :stroke-width="1.5" />一键载入 3:4 画布
              </button>
            </article>

            <span v-if="m.meta?.model && !m.pending" class="meta num">
              {{ m.meta.provider ? `${m.meta.provider} · ` : '' }}{{ m.meta.model }}{{ m.meta.latency_ms ? ` · ${m.meta.latency_ms}ms` : '' }}
            </span>
          </div>
        </div>
      </template>
    </div>

    <div class="composer">
      <button v-if="llm.messages.length" class="icon-btn clr" title="清空对话" @click="llm.clearChat()">
        <Trash2 :size="15" :stroke-width="1.5" />
      </button>
      <div class="box">
        <textarea
          ref="input"
          v-model="draft"
          rows="1"
          placeholder="问问国模顾问：今天约会怎么穿？"
          enterkeyhint="send"
          @input="autoGrow"
          @keydown="onKey"
        />
        <button class="send" :disabled="!draft.trim() || llm.sending" aria-label="发送" @click="send()">
          <Loader2 v-if="llm.sending" :size="15" :stroke-width="1.75" class="spin" />
          <ArrowUp v-else :size="16" :stroke-width="1.75" />
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.chat {
  display: flex;
  flex-direction: column;
  min-height: 0;
  height: 100%;
}
.quick {
  flex: none;
  display: flex;
  gap: 6px;
  overflow-x: auto;
  scrollbar-width: none;
  padding-bottom: 10px;
}
.quick::-webkit-scrollbar {
  display: none;
}
.q-chip {
  flex: none;
  max-width: 230px;
  padding: 7px 12px;
  border-radius: 14px;
  border: 1px solid var(--line);
  background: var(--white);
  font-size: 12px;
  line-height: 1.35;
  text-align: left;
  color: var(--ink-2);
  transition: all 0.18s var(--ease);
}
.q-chip:hover:not(:disabled) {
  border-color: var(--cocoa);
  color: var(--cocoa);
}
:not(.full) > .quick {
  flex-wrap: wrap;
}
:not(.full) > .quick .q-chip {
  max-width: none;
}
.stream {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 4px 2px 12px;
  overscroll-behavior: contain;
}
.cfg-hint {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding: 10px 12px;
  border-radius: var(--r-md);
  background: var(--gold-soft);
  color: var(--cocoa);
  font-size: 12px;
}
.cfg-hint span {
  flex: 1;
  min-width: 150px;
}
.intro {
  padding: 18px 4px 6px;
}
.intro .lead {
  margin: 0 0 6px;
  font-size: 24px;
  font-style: italic;
}
.intro .muted {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.6;
}
.row {
  display: flex;
  gap: 8px;
}
.row.user {
  justify-content: flex-end;
}
.bubble {
  max-width: 86%;
  padding: 9px 13px;
  font-size: 13px;
  line-height: 1.6;
  word-break: break-word;
}
.user-b {
  background: var(--ink);
  color: var(--paper);
  border-radius: 16px 16px 4px 16px;
  white-space: pre-wrap;
}
.avatar {
  flex: none;
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: var(--cocoa);
  color: #f3e9dc;
  font-size: 14px;
  font-weight: 600;
  margin-top: 2px;
}
.ai-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: flex-start;
}
.ai-b {
  max-width: 100%;
  background: var(--white);
  border: 1px solid var(--line);
  border-radius: 4px 16px 16px 16px;
}
.ai-b.err {
  background: var(--warn-soft);
  border-color: rgba(154, 74, 50, 0.2);
  color: var(--warn);
}
.md :deep(p) {
  margin: 0 0 6px;
}
.md :deep(p:last-child) {
  margin-bottom: 0;
}
.md :deep(ul),
.md :deep(ol) {
  margin: 4px 0 6px;
  padding-left: 18px;
}
.md :deep(li) {
  margin: 2px 0;
}
.md :deep(h5) {
  margin: 8px 0 4px;
  font-family: var(--serif);
  font-size: 15px;
}
.md :deep(code) {
  font-family: var(--mono);
  font-size: 11.5px;
  background: var(--paper);
  padding: 1px 5px;
  border-radius: 4px;
}
.typing {
  display: inline-flex;
  gap: 4px;
  padding: 13px 14px;
}
.typing i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--ink-4);
  animation: blink 1.2s infinite ease-in-out;
}
.typing i:nth-child(2) {
  animation-delay: 0.15s;
}
.typing i:nth-child(3) {
  animation-delay: 0.3s;
}
@keyframes blink {
  0%,
  80%,
  100% {
    opacity: 0.25;
    transform: translateY(0);
  }
  40% {
    opacity: 1;
    transform: translateY(-2px);
  }
}
.look {
  width: 100%;
  max-width: 340px;
  padding: 12px;
  border-radius: var(--r-md);
  background: linear-gradient(180deg, #fff, #faf7f1);
  border: 1px solid rgba(155, 119, 72, 0.3);
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.look header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.lk-score {
  font-size: 15px;
  font-weight: 500;
}
.lk-title {
  margin: 0;
  font-size: 17px;
  line-height: 1.2;
}
.lk-thumbs {
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  gap: 4px;
}
.lk-thumb {
  aspect-ratio: 1;
  border-radius: 8px;
  background: var(--stone);
  display: grid;
  place-items: center;
}
.lk-thumb.wish {
  box-shadow: 0 0 0 1px var(--gold) inset;
}
.lk-thumb img {
  width: 82%;
  height: 82%;
  object-fit: contain;
  filter: drop-shadow(0 2px 2px rgba(40, 30, 20, 0.16));
}
.lk-notes {
  margin: 0;
  padding-left: 16px;
  font-size: 11.5px;
  color: var(--ink-3);
  line-height: 1.5;
}
.meta {
  font-size: 10px;
  color: var(--ink-4);
  padding-left: 2px;
}
.composer {
  flex: none;
  display: flex;
  align-items: flex-end;
  gap: 6px;
  padding-top: 8px;
}
.clr {
  flex: none;
  margin-bottom: 4px;
}
.box {
  flex: 1;
  display: flex;
  align-items: flex-end;
  gap: 6px;
  padding: 5px 5px 5px 14px;
  border-radius: 22px;
  border: 1px solid var(--line-2);
  background: var(--white);
  transition: border-color 0.18s, box-shadow 0.18s;
}
.box:focus-within {
  border-color: var(--ink);
  box-shadow: 0 0 0 3px rgba(20, 19, 18, 0.05);
}
.box textarea {
  flex: 1;
  border: 0;
  outline: none;
  resize: none;
  background: transparent;
  font-size: 13.5px;
  line-height: 1.5;
  padding: 6px 0;
  max-height: 132px;
}
.send {
  flex: none;
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--ink);
  color: var(--paper);
  transition: transform 0.15s var(--ease), opacity 0.15s;
}
.send:active:not(:disabled) {
  transform: scale(0.92);
}
.full .box textarea {
  font-size: 16px; /* avoid iOS zoom */
}
</style>
