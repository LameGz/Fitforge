<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Copy,
  Download,
  Eye,
  Loader2,
  Sparkles,
  Wand2,
} from 'lucide-vue-next'
import type { Item, Placement } from '@/types'
import type { CritiqueResult, FixOption } from '@/types/v2'
import {
  DIM_ORDER,
  evidenceOf,
  FATAL_LABEL,
  FIX_VERB,
  flattenColorRatio,
  gradeColor,
  shareUrlFor,
} from '@/utils/critique'
import { copyText, cutoutOf } from '@/utils/catalog'
import { downloadCritiquePoster, PIECE_BASE } from '@/utils/poster'
import { useUiStore } from '@/stores/ui'
import VisualRadar from './VisualRadar.vue'

const props = withDefaults(
  defineProps<{
    critique: CritiqueResult
    placements?: Placement[]
    itemById?: (id: string) => Item | undefined
    fixOptions?: FixOption[]
    fixing?: boolean
    readonly?: boolean
    compact?: boolean
    title?: string
  }>(),
  {
    placements: () => [],
    itemById: undefined,
    fixOptions: () => [],
    fixing: false,
    readonly: false,
    compact: false,
    title: '',
  },
)

const emit = defineEmits<{
  applyFix: [itemIds: string[]]
  requestMoreFixes: []
}>()

const ui = useUiStore()
const activePin = ref<number>(0)
const showAfter = ref(false)
const exporting = ref(false)
const imgFailed = ref<Record<string, boolean>>({})

watch(
  () => props.critique.critique_id,
  () => {
    activePin.value = 0
    showAfter.value = false
  },
)

const ev = computed(() => evidenceOf(props.critique))
const stampColor = computed(() => gradeColor(props.critique.grade))
const swatches = computed(() => flattenColorRatio(props.critique.color_ratio))
const sortedPlacements = computed(() =>
  [...(props.placements || [])]
    .sort((a, b) => a.z - b.z)
    .map((p) => ({ p, item: props.itemById?.(p.item_id) }))
    .filter((x): x is { p: Placement; item: Item } => !!x.item),
)

const activeFatal = computed(() => props.critique.fatal[activePin.value] ?? null)
const hasUpgrade = computed(() => !!props.critique.one_fix && !!props.critique.after)
const scoreDelta = computed(() =>
  props.critique.after ? Math.max(0, props.critique.after.overall - props.critique.overall) : 0,
)

function applyMainFix() {
  if (!props.critique.after) return
  emit('applyFix', props.critique.after.item_ids)
}

function applyOption(opt: FixOption) {
  if (opt.after?.item_ids.length) {
    emit('applyFix', opt.after.item_ids)
  }
}

async function copyShareLink() {
  if (!props.critique.critique_id) return
  const url = shareUrlFor(props.critique.critique_id)
  if (await copyText(url)) ui.toast('已复制验收分享链接', 'success')
}

async function exportPoster() {
  exporting.value = true
  try {
    await downloadCritiquePoster(
      {
        critique: props.critique,
        placements: props.placements,
        itemById: props.itemById,
        title: props.title || 'Fitforge 视觉验收报告',
      },
      ui.shell === 'mobile',
    )
    ui.toast('3:4 验收海报已生成', 'success')
  } catch (e) {
    ui.toast((e as Error).message || '海报导出失败', 'error')
  } finally {
    exporting.value = false
  }
}
</script>

<template>
  <article class="critic-card" :class="{ compact }">
    <!-- ── Stage: 3:4 Collage/Flatlay + C1-C5 Pins + Tilted Grade Stamp ── -->
    <div class="stage-wrap">
      <div class="stage">
        <img
          v-if="critique.collage_url && !imgFailed.collage"
          class="collage-img"
          :src="critique.collage_url"
          alt="穿搭拼图"
          @error="imgFailed.collage = true"
        />
        <div v-else-if="sortedPlacements.length" class="flatlay">
          <div
            v-for="{ p, item } in sortedPlacements"
            :key="p.item_id"
            class="f-piece"
            :style="{
              left: `${p.x * 100}%`,
              top: `${p.y * 100}%`,
              width: `${PIECE_BASE * p.scale * 100}%`,
              zIndex: p.z,
              transform: `translate(-50%, -50%) rotate(${p.rotation}deg)`,
            }"
          >
            <img class="garment" :src="cutoutOf(item)" :alt="item.name" />
          </div>
        </div>
        <div v-else class="stage-empty">
          <Eye :size="24" :stroke-width="1.3" />
          <span>3:4 视觉验收台</span>
        </div>

        <!-- C1–C5 bbox red pins -->
        <button
          v-for="(f, idx) in critique.fatal"
          :key="`${f.code}-${idx}`"
          class="pin"
          :class="{ on: activePin === idx }"
          :style="{
            left: `${(f.bbox[0] + f.bbox[2] / 2) * 100}%`,
            top: `${(f.bbox[1] + f.bbox[3] / 2) * 100}%`,
          }"
          :title="`${f.code} · ${FATAL_LABEL[f.code] || f.region}`"
          @click="activePin = idx"
        >
          {{ f.code }}
        </button>

        <!-- Tilted -8deg Editorial Grade Stamp -->
        <div class="stamp" :style="{ borderColor: stampColor, color: stampColor }">
          <b class="serif g">{{ critique.grade }}</b>
          <span class="num s">{{ critique.overall }}</span>
        </div>

        <!-- Honest Evidence Level Pill -->
        <span class="ev-pill" :class="ev.tone" :title="ev.desc">{{ ev.label }}</span>
      </div>

      <!-- Active Pin Popover -->
      <div v-if="activeFatal" class="pin-note">
        <div class="pin-head">
          <span class="badge warn">{{ activeFatal.code }} · {{ FATAL_LABEL[activeFatal.code] || activeFatal.region }}</span>
          <span v-for="rid in activeFatal.rule_ids.slice(0, 3)" :key="rid" class="badge">{{ rid }}</span>
        </div>
        <p class="pin-seen"><b>看到：</b>{{ activeFatal.seen }}</p>
        <p class="pin-why"><b>原因：</b>{{ activeFatal.why }}</p>
      </div>
    </div>

    <!-- ── Sharp Verdict Headline ── -->
    <header class="verdict">
      <p class="serif headline">“{{ critique.headline }}”</p>
      <p v-if="critique.local_note" class="local-note">{{ critique.local_note }}</p>
    </header>

    <!-- ── 5-Axis Radar + Bars ── -->
    <section class="panel">
      <div class="sec-row">
        <span class="eyebrow">5-AXIS VISUAL AUDIT</span>
        <span v-if="hasUpgrade" class="legend">
          <i>当前</i> · <i class="after-l">改后虚线</i>
        </span>
      </div>
      <div class="radar-grid">
        <VisualRadar :dims="critique.dims" :after-dims="critique.after?.dims" :size="compact ? 186 : 210" />
        <div class="dim-list">
          <div v-for="k in DIM_ORDER" :key="k" class="dim-row">
            <div class="dim-top">
              <span>{{ critique.dims[k].label }}</span>
              <b class="num">
                {{ critique.dims[k].score }}
                <em v-if="critique.after?.dims?.[k] && (critique.after.dims[k]!.score > critique.dims[k].score)" class="up">
                  → {{ critique.after.dims[k]!.score }}
                </em>
              </b>
            </div>
            <div class="bar"><span :style="{ width: `${critique.dims[k].score}%` }" /></div>
            <p v-if="critique.dims[k].note" class="dim-note">{{ critique.dims[k].note }}</p>
          </div>
        </div>
      </div>
    </section>

    <!-- ── 60/30/10 Color Ratio + A1-A4 Anchors ── -->
    <section v-if="swatches.length || Object.keys(critique.anchors).length" class="panel">
      <div v-if="swatches.length" class="color-sec">
        <div class="sec-row">
          <span class="eyebrow">色彩结构 · 60 / 30 / 10</span>
          <span v-if="critique.color_ratio?.temp" class="badge">{{ critique.color_ratio.temp }}</span>
        </div>
        <div class="c-bar">
          <span
            v-for="(item, idx) in swatches"
            :key="idx"
            :style="{ background: item.swatch.hex, flexGrow: Math.max(item.swatch.ratio ?? 0.15, 0.08) }"
            :title="`${item.swatch.name} ${Math.round((item.swatch.ratio ?? 0) * 100)}%`"
          />
        </div>
        <div class="c-chips">
          <span v-for="(item, idx) in swatches" :key="idx" class="c-chip">
            <i :style="{ background: item.swatch.hex }" />
            {{ item.swatch.name }}
            <b v-if="item.swatch.ratio" class="num">{{ Math.round(item.swatch.ratio * 100) }}%</b>
          </span>
        </div>
      </div>
      <div v-if="Object.keys(critique.anchors).length" class="anchors">
        <span
          v-for="(st, k) in critique.anchors"
          :key="k"
          class="badge"
          :class="st === 'pass' ? 'ok' : st === 'warn' ? 'warn' : ''"
        >
          {{ k }} · {{ st === 'pass' ? '通过' : st === 'warn' ? '待调' : st }}
        </span>
      </div>
    </section>

    <!-- ── Expert One-Fix Before -> After ── -->
    <section v-if="hasUpgrade && critique.one_fix && critique.after" class="panel fix-panel">
      <div class="sec-row">
        <span class="eyebrow">专家一刀改 · BEFORE → AFTER</span>
        <span class="badge ok">+{{ scoreDelta }} 分</span>
      </div>
      <div class="ba-score">
        <div class="ba-box">
          <span class="muted">当前</span>
          <b class="serif">{{ critique.overall }} <small>{{ critique.grade }}</small></b>
        </div>
        <ArrowRight :size="18" :stroke-width="1.75" class="ba-arrow" />
        <div class="ba-box after">
          <span class="muted">改后</span>
          <b class="serif">{{ critique.after.overall }} <small>{{ critique.after.grade }}</small></b>
        </div>
      </div>
      <p class="fix-inst">
        <span class="badge gold">{{ FIX_VERB[critique.one_fix.action] || '调整' }}</span>
        {{ critique.one_fix.instruction }}
      </p>
      <p v-if="critique.after.headline" class="after-head">改后效果：{{ critique.after.headline }}</p>

      <div v-if="!readonly" class="fix-acts">
        <button class="btn btn-ink btn-sm" @click="applyMainFix">
          <Wand2 :size="13" :stroke-width="1.75" />一键应用到画布
        </button>
        <button class="btn btn-line btn-sm" :disabled="fixing" @click="$emit('requestMoreFixes')">
          <Loader2 v-if="fixing" :size="13" class="spin" />
          <Sparkles v-else :size="13" :stroke-width="1.5" />
          查看 Top-3 单件替换
        </button>
      </div>

      <!-- Ranked Top-3 Single-Item Repairs -->
      <div v-if="fixOptions.length" class="opt-list">
        <div v-for="(opt, idx) in fixOptions" :key="idx" class="opt-row">
          <div class="opt-info">
            <span class="badge ok">+{{ opt.delta }}</span>
            <span>{{ opt.one_fix.instruction }}</span>
          </div>
          <button v-if="!readonly" class="btn btn-ghost btn-sm" @click="applyOption(opt)">选用</button>
        </div>
      </div>
    </section>

    <section v-else class="panel pass-panel">
      <CheckCircle2 :size="16" :stroke-width="1.75" />
      <span>无致命硬伤，已进入可直接出门的闭环状态。</span>
    </section>

    <!-- ── Side-by-Side Reference Anatomy Diagrams ── -->
    <section v-if="critique.references.length" class="panel">
      <span class="eyebrow">对标视觉解剖图版</span>
      <div class="ref-list">
        <div v-for="refCard in critique.references" :key="refCard.card_id" class="ref-card">
          <div class="ref-thumb stone">
            <img
              v-if="refCard.image && !imgFailed[refCard.card_id]"
              :src="refCard.image"
              :alt="refCard.title"
              loading="lazy"
              @error="imgFailed[refCard.card_id] = true"
            />
            <span v-else class="ref-fallback num">{{ refCard.card_id }}</span>
          </div>
          <div class="ref-body">
            <div class="ref-top">
              <span class="badge gold">{{ refCard.card_id }}</span>
              <b class="ref-t">{{ refCard.title }}</b>
            </div>
            <div v-if="refCard.matched_on.length" class="ref-tags">
              <span v-for="m in refCard.matched_on.slice(0, 3)" :key="m" class="badge">{{ m }}</span>
            </div>
            <p class="ref-note">{{ refCard.comparison_note }}</p>
          </div>
        </div>
      </div>
    </section>

    <!-- ── Wear Actions + Evidence Transparency ── -->
    <section v-if="critique.wear_actions.length" class="panel">
      <span class="eyebrow">出门穿法动作清单</span>
      <ul class="actions">
        <li v-for="(act, idx) in critique.wear_actions" :key="idx">{{ act }}</li>
      </ul>
    </section>

    <details v-if="critique.evidence.observed.length || critique.evidence.inferred.length" class="ev-detail">
      <summary><AlertTriangle :size="12" :stroke-width="1.6" /> 验收证据边界（看到 vs 推论）</summary>
      <div class="ev-cols">
        <div v-if="critique.evidence.observed.length">
          <b>已观察依据</b>
          <ul>
            <li v-for="(x, i) in critique.evidence.observed" :key="i">{{ x }}</li>
          </ul>
        </div>
        <div v-if="critique.evidence.inferred.length">
          <b>需实穿确认</b>
          <ul>
            <li v-for="(x, i) in critique.evidence.inferred" :key="i">{{ x }}</li>
          </ul>
        </div>
      </div>
    </details>

    <!-- ── Export Poster & Share Bar ── -->
    <footer class="card-foot">
      <button class="btn btn-gold btn-sm" :disabled="exporting" @click="exportPoster">
        <Loader2 v-if="exporting" :size="14" class="spin" />
        <Download v-else :size="14" :stroke-width="1.75" />
        导出 3:4 验收海报
      </button>
      <button v-if="critique.critique_id" class="btn btn-line btn-sm" @click="copyShareLink">
        <Copy :size="13" :stroke-width="1.6" />复制分享链接
      </button>
    </footer>
  </article>
</template>

<style scoped>
.critic-card {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.stage-wrap {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.stage {
  position: relative;
  width: 100%;
  aspect-ratio: 3 / 4;
  border-radius: var(--r-md);
  overflow: hidden;
  background: radial-gradient(110% 80% at 50% 40%, #fbfaf6 0%, #f4f1ea 60%, #eae5da 100%);
  border: 1px solid var(--line);
}
.collage-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.flatlay {
  position: absolute;
  inset: 0;
}
.f-piece {
  position: absolute;
  transform-origin: center center;
}
.f-piece img {
  width: 100%;
  height: auto;
}
.stage-empty {
  position: absolute;
  inset: 0;
  display: grid;
  place-content: center;
  justify-items: center;
  gap: 6px;
  color: var(--ink-4);
  font-size: 12px;
}
.pin {
  position: absolute;
  transform: translate(-50%, -50%);
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: rgba(179, 38, 30, 0.9);
  color: #fff;
  border: 2px solid #faf8f3;
  font-family: var(--mono);
  font-size: 10.5px;
  font-weight: 700;
  z-index: 60;
  box-shadow: 0 4px 12px rgba(179, 38, 30, 0.45);
  transition: transform 0.16s var(--ease);
}
.pin.on {
  transform: translate(-50%, -50%) scale(1.18);
  background: #b3261e;
}
.stamp {
  position: absolute;
  top: 12px;
  right: 12px;
  z-index: 50;
  width: 62px;
  height: 62px;
  border: 2.5px solid;
  border-radius: 10px;
  background: rgba(250, 248, 243, 0.93);
  transform: rotate(-8deg);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  line-height: 1;
  box-shadow: 0 8px 18px -10px rgba(20, 19, 18, 0.35);
}
.stamp .g {
  font-size: 30px;
}
.stamp .s {
  font-size: 10.5px;
  font-weight: 600;
  margin-top: 2px;
}
.ev-pill {
  position: absolute;
  left: 10px;
  bottom: 10px;
  z-index: 50;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 10px;
  font-weight: 600;
  backdrop-filter: blur(8px);
}
.ev-pill.vlm {
  background: rgba(77, 107, 79, 0.9);
  color: #f6f4ef;
}
.ev-pill.offline {
  background: rgba(20, 19, 18, 0.78);
  color: #f6f4ef;
}
.ev-pill.demo {
  background: rgba(155, 119, 72, 0.9);
  color: #fff;
}
.pin-note {
  padding: 10px 12px;
  border-radius: var(--r-md);
  background: var(--warn-soft);
  border: 1px solid rgba(154, 74, 50, 0.22);
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 12px;
}
.pin-head {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}
.pin-seen,
.pin-why {
  margin: 0;
  color: var(--ink-2);
  line-height: 1.45;
}
.verdict {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.headline {
  margin: 0;
  font-size: 20px;
  line-height: 1.3;
  color: var(--ink);
}
.local-note {
  margin: 0;
  font-size: 11px;
  color: var(--ink-3);
}
.panel {
  padding: 14px;
  border-radius: var(--r-md);
  background: var(--white);
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.sec-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.legend {
  font-size: 10.5px;
  color: var(--ink-3);
}
.legend i {
  font-style: normal;
}
.legend .after-l {
  color: var(--ok);
}
.radar-grid {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.dim-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.dim-row {
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.dim-top {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
}
.dim-top em.up {
  font-style: normal;
  color: var(--ok);
  margin-left: 3px;
}
.bar {
  height: 5px;
  border-radius: 99px;
  background: rgba(20, 19, 18, 0.08);
  overflow: hidden;
}
.bar span {
  display: block;
  height: 100%;
  background: var(--cocoa);
  border-radius: 99px;
}
.dim-note {
  margin: 0;
  font-size: 11.5px;
  color: var(--ink-3);
  line-height: 1.45;
}
.color-sec {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.c-bar {
  display: flex;
  height: 10px;
  border-radius: 6px;
  overflow: hidden;
  gap: 2px;
}
.c-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 11.5px;
  color: var(--ink-2);
}
.c-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.c-chip i {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  box-shadow: 0 0 0 1px rgba(20, 19, 18, 0.14);
}
.anchors {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.fix-panel {
  border-color: rgba(155, 119, 72, 0.35);
  background: linear-gradient(180deg, #fffdf9 0%, #ffffff 100%);
}
.ba-score {
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
  gap: 8px;
}
.ba-box {
  padding: 8px 10px;
  border-radius: var(--r-sm);
  background: var(--paper);
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 11px;
}
.ba-box b {
  font-size: 26px;
  line-height: 1;
}
.ba-box small {
  font-size: 14px;
  color: var(--ink-3);
}
.ba-box.after {
  background: var(--ok-soft);
  color: var(--ok);
}
.ba-arrow {
  color: var(--gold);
}
.fix-inst {
  margin: 0;
  font-size: 13px;
  line-height: 1.5;
  display: flex;
  align-items: flex-start;
  gap: 6px;
}
.after-head {
  margin: 0;
  font-size: 12px;
  color: var(--ok);
}
.fix-acts {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.opt-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding-top: 6px;
  border-top: 1px dashed var(--line);
}
.opt-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 12px;
}
.opt-info {
  display: flex;
  align-items: center;
  gap: 6px;
}
.pass-panel {
  flex-direction: row;
  align-items: center;
  color: var(--ok);
  background: var(--ok-soft);
  border-color: rgba(77, 107, 79, 0.25);
  font-size: 12.5px;
}
.ref-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.ref-card {
  display: grid;
  grid-template-columns: 76px 1fr;
  gap: 10px;
  align-items: start;
}
.ref-thumb {
  width: 76px;
  aspect-ratio: 3 / 4;
  border-radius: var(--r-sm);
  overflow: hidden;
  display: grid;
  place-items: center;
  border: 1px solid var(--line);
}
.ref-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.ref-fallback {
  font-size: 11px;
  color: var(--ink-3);
}
.ref-body {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}
.ref-top {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.ref-t {
  font-size: 12.5px;
}
.ref-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.ref-note {
  margin: 0;
  font-size: 11.5px;
  color: var(--ink-3);
  line-height: 1.45;
}
.actions {
  margin: 0;
  padding-left: 18px;
  display: flex;
  flex-direction: column;
  gap: 5px;
  font-size: 12.5px;
  color: var(--ink-2);
}
.ev-detail {
  font-size: 11.5px;
  color: var(--ink-3);
  padding: 8px 12px;
  border-radius: var(--r-sm);
  background: rgba(20, 19, 18, 0.03);
}
.ev-detail summary {
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.ev-cols {
  margin-top: 8px;
  display: grid;
  gap: 8px;
}
.ev-cols ul {
  margin: 4px 0 0;
  padding-left: 16px;
}
.card-foot {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
</style>
