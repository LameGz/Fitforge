<script setup lang="ts">
import { computed } from 'vue'
import { ArrowRight, CalendarCheck2, Eye, Sparkles, Wand2 } from 'lucide-vue-next'
import MStyleView from './MStyleView.vue'
import { useSessionStore } from '@/stores/session'
import { useCriticStore } from '@/stores/critic'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'
import { cutoutOf } from '@/utils/catalog'
import { PIECE_BASE } from '@/utils/poster'

const session = useSessionStore()
const critic = useCriticStore()
const studio = useStudioStore()
const ui = useUiStore()

const arch = computed(() => critic.activeArchetype)
const demoSorted = computed(() =>
  [...critic.demoPlacements]
    .sort((a, b) => a.z - b.z)
    .map((p) => ({ p, item: critic.demoItemById(p.item_id) }))
    .filter((x): x is { p: (typeof critic.demoPlacements)[number]; item: NonNullable<ReturnType<typeof critic.demoItemById>> } => !!x.item),
)

async function inspectDemoLook() {
  ui.mobileTab = 'critic'
  await critic.runDemoCritique()
}

async function inspectPrivateCanvas() {
  ui.mobileTab = 'critic'
  await critic.reviewPrivate({
    item_ids: studio.placed.map((p) => p.item_id),
    weather: studio.weather,
    occasion: studio.occasion,
    locked_item_ids: studio.anchorId ? [studio.anchorId] : [],
  })
}
</script>

<template>
  <!-- ── Public Promo Sandbox (Zero Private Data) ── -->
  <div v-if="session.isDemo" class="promo-page">
    <section class="hero">
      <span class="eyebrow">FITFORGE · 视觉驱动男装审美专家</span>
      <h1 class="serif h-t">10 秒看穿穿搭硬伤，<br />一刀改出高级轮廓。</h1>
      <p class="muted h-sub">
        不是千篇一律的“黑白灰百搭”。用 5 套视觉解剖语法 + C1–C5 红点定位，先找出哪一寸出问题，再给只改 1 件的 Before → After。
      </p>
      <div class="hero-acts">
        <button class="btn btn-ink" @click="ui.mobileOverlay = 'onboarding'">
          <Sparkles :size="14" :stroke-width="1.75" />30 秒定制风格卡
        </button>
        <button class="btn btn-gold" @click="inspectDemoLook">
          <Eye :size="14" :stroke-width="1.75" />立刻看验收报告
        </button>
      </div>
    </section>

    <!-- 3 Archetype Switcher -->
    <section class="sec">
      <div class="sec-top">
        <span class="eyebrow">选你的参考体型 · 公开示范沙箱</span>
        <span class="badge gold">零隐私公开版</span>
      </div>
      <div class="arch-row">
        <button
          v-for="a in critic.archetypes"
          :key="a.archetype_id"
          class="arch-card"
          :class="{ on: critic.activeArchetypeId === a.archetype_id }"
          @click="critic.selectArchetype(a.archetype_id)"
        >
          <b>{{ a.label }}</b>
          <span class="muted">{{ a.tagline }}</span>
          <div class="sw-row">
            <i v-for="(c, idx) in a.palette.slice(0, 4)" :key="idx" :style="{ background: c.hex }" />
          </div>
        </button>
      </div>
    </section>

    <!-- Active Archetype Bio & Looks -->
    <section v-if="arch" class="sec card bio-card">
      <div class="sec-top">
        <h3 class="h-section">{{ arch.label }}</h3>
        <span class="num muted">{{ arch.height_cm }}cm / {{ arch.weight_kg }}kg</span>
      </div>
      <p class="muted bio-p">{{ arch.summary }}</p>
      <div class="look-pills">
        <button
          v-for="lk in arch.looks"
          :key="lk.look_id"
          class="chip"
          :class="{ on: lk.item_ids.every((id) => critic.demoSelectedIds.includes(id)) && lk.item_ids.length === critic.demoSelectedIds.length }"
          @click="critic.selectDemoLook(lk.item_ids, lk.critique)"
        >
          {{ lk.title }}
        </button>
      </div>
    </section>

    <!-- Live 3:4 Demo Flatlay -->
    <section class="sec">
      <div class="demo-stage">
        <div class="masthead">
          <span>FITFORGE DEMO</span>
          <span class="num">{{ demoSorted.length }} PIECES</span>
        </div>
        <div
          v-for="{ p, item } in demoSorted"
          :key="p.item_id"
          class="d-piece"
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
        <button class="stage-cta btn btn-ink" @click="inspectDemoLook">
          <Wand2 :size="14" />交给视觉验收专家 <ArrowRight :size="14" />
        </button>
      </div>
    </section>

    <!-- Generated Style Card Banner -->
    <section v-if="critic.styleCard" class="sec card sc-banner" @click="ui.mobileTab = 'me'">
      <div>
        <span class="eyebrow">我的个人风格卡已生成</span>
        <b>{{ critic.styleCard.style_title }}</b>
      </div>
      <ArrowRight :size="16" />
    </section>
  </div>

  <!-- ── Private Atelier Today View (Upgraded MStyleView) ── -->
  <div v-else class="priv-wrap">
    <div class="quick-bar">
      <button class="q-btn gold" :disabled="!studio.placed.length" @click="inspectPrivateCanvas">
        <Eye :size="14" :stroke-width="1.75" />送去视觉验收
      </button>
      <button class="q-btn" @click="ui.mobileTab = 'me'">
        <CalendarCheck2 :size="14" :stroke-width="1.6" />今日已穿打卡
      </button>
    </div>
    <div class="priv-body">
      <MStyleView />
    </div>
  </div>
</template>

<style scoped>
.promo-page {
  position: absolute;
  inset: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 12px 16px 32px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.hero {
  padding: 18px 16px;
  border-radius: var(--r-lg);
  background: linear-gradient(155deg, #ffffff 0%, #f5efe4 100%);
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.h-t {
  margin: 0;
  font-size: 30px;
  line-height: 1.15;
}
.h-sub {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.55;
}
.hero-acts {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 4px;
}
.sec {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.sec-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.arch-row {
  display: flex;
  gap: 10px;
  overflow-x: auto;
  scrollbar-width: none;
  margin: 0 -16px;
  padding: 2px 16px;
}
.arch-row::-webkit-scrollbar {
  display: none;
}
.arch-card {
  flex: none;
  width: 210px;
  padding: 12px;
  border-radius: var(--r-md);
  background: var(--white);
  border: 1px solid var(--line);
  text-align: left;
  display: flex;
  flex-direction: column;
  gap: 5px;
  transition: border-color 0.16s;
}
.arch-card b {
  font-size: 13.5px;
}
.arch-card span {
  font-size: 11px;
  line-height: 1.4;
}
.arch-card.on {
  border-color: var(--ink);
  box-shadow: 0 0 0 1px var(--ink) inset;
  background: #fbf8f1;
}
.sw-row {
  display: flex;
  gap: 5px;
  margin-top: 3px;
}
.sw-row i {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  box-shadow: 0 0 0 1px rgba(20, 19, 18, 0.14);
}
.bio-card {
  padding: 14px;
}
.bio-p {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
}
.look-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.demo-stage {
  position: relative;
  width: 100%;
  aspect-ratio: 3 / 4;
  border-radius: var(--r-lg);
  overflow: hidden;
  background: radial-gradient(110% 80% at 50% 40%, #fbfaf6 0%, #f4f1ea 60%, #eae5da 100%);
  border: 1px solid var(--line);
}
.masthead {
  position: absolute;
  top: 12px;
  left: 14px;
  right: 14px;
  display: flex;
  justify-content: space-between;
  font-size: 10px;
  letter-spacing: 0.2em;
  color: var(--ink-3);
}
.d-piece {
  position: absolute;
  transform-origin: center center;
}
.d-piece img {
  width: 100%;
  height: auto;
}
.stage-cta {
  position: absolute;
  left: 50%;
  bottom: 14px;
  transform: translateX(-50%);
  z-index: 60;
}
.sc-banner {
  padding: 12px 14px;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  cursor: pointer;
}
.sc-banner b {
  display: block;
  margin-top: 2px;
  font-size: 13.5px;
}
.priv-wrap {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
}
.quick-bar {
  flex: none;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  padding: 8px 16px 4px;
  background: var(--paper);
}
.q-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 36px;
  border-radius: 999px;
  border: 1px solid var(--line-2);
  background: var(--white);
  font-size: 12px;
  font-weight: 500;
}
.q-btn.gold {
  background: var(--cocoa);
  border-color: var(--cocoa);
  color: #f6efe6;
}
.priv-body {
  flex: 1;
  min-height: 0;
  position: relative;
}
</style>
