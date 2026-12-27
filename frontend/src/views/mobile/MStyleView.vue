<script setup lang="ts">
import { ref } from 'vue'
import {
  Sparkles,
  SlidersHorizontal,
  Shirt,
  LayoutTemplate,
  BookmarkPlus,
  Share,
  BringToFront,
  SendToBack,
  Crown,
  Trash2,
  Loader2,
  X,
} from 'lucide-vue-next'
import WeatherPill from '@/components/common/WeatherPill.vue'
import BottomSheet from '@/components/common/BottomSheet.vue'
import ColorStrip from '@/components/common/ColorStrip.vue'
import OutfitCanvas from '@/components/studio/OutfitCanvas.vue'
import RouteCard from '@/components/studio/RouteCard.vue'
import RouteControls from '@/components/studio/RouteControls.vue'
import ItemPicker from '@/components/studio/ItemPicker.vue'
import DiagnosisPanel from '@/components/studio/DiagnosisPanel.vue'
import OutfitAlbum from '@/components/studio/OutfitAlbum.vue'
import { SCALE_MAX, SCALE_MIN, useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'
import { downloadPoster } from '@/utils/poster'

const studio = useStudioStore()
const ui = useUiStore()
const pickerOpen = ref(false)
const briefOpen = ref(false)
const exporting = ref(false)
const scroller = ref<HTMLElement | null>(null)

function onScale(e: Event) {
  const v = Number((e.target as HTMLInputElement).value)
  if (studio.selectedId) studio.updatePlacement(studio.selectedId, { scale: v })
}
function onRotate(e: Event) {
  const v = Number((e.target as HTMLInputElement).value)
  if (studio.selectedId) studio.updatePlacement(studio.selectedId, { rotation: v })
}
async function generate() {
  briefOpen.value = false
  await studio.recommend()
}
async function exportPng() {
  if (!studio.placed.length) return ui.toast('画布还是空的', 'error')
  exporting.value = true
  try {
    await downloadPoster(
      {
        placements: studio.placed,
        itemById: studio.itemById,
        title: studio.lookTitle || 'Today’s Look',
        subtitle: studio.evaluation?.summary,
        colors: studio.evaluation?.color_breakdown,
        score: studio.evaluation?.score ?? null,
      },
      true,
    )
  } catch (e) {
    ui.toast((e as Error).message, 'error')
  } finally {
    exporting.value = false
  }
}
</script>

<template>
  <div ref="scroller" class="m-page">
    <header class="m-head">
      <div>
        <span class="eyebrow">Today’s Look</span>
        <h1 class="serif title">造型</h1>
      </div>
      <WeatherPill />
    </header>

    <!-- route pills -->
    <div class="routes">
      <button class="gen" :disabled="studio.recommending" @click="generate">
        <Loader2 v-if="studio.recommending" :size="16" :stroke-width="1.5" class="spin" />
        <Sparkles v-else :size="16" :stroke-width="1.5" />
        <span>{{ studio.recommendations.length ? '重新生成' : '生成 4 套' }}</span>
      </button>
      <button class="icon-btn brief" aria-label="定制条件" @click="briefOpen = true">
        <SlidersHorizontal :size="17" :stroke-width="1.5" />
      </button>
      <RouteCard
        v-for="r in studio.recommendations"
        :key="r.tier"
        :rec="r"
        variant="pill"
        :active="studio.activeTier === r.tier"
        @select="studio.loadRecommendation(r)"
      />
    </div>

    <!-- canvas -->
    <div class="canvas-wrap">
      <OutfitCanvas touch @request-pick="pickerOpen = true" />
      <span v-if="studio.evaluation" class="score-chip">
        <span class="serif">{{ Math.round(studio.evaluation.score) }}</span>
        <Loader2 v-if="studio.evaluating" :size="10" class="spin" />
      </span>
    </div>

    <!-- control dock -->
    <Transition name="fade" mode="out-in">
      <div v-if="studio.selected" key="sel" class="dock sel">
        <div class="dock-top">
          <span class="sel-name">{{ studio.selectedItem?.name }}</span>
          <button class="icon-btn" aria-label="取消选择" @click="studio.selectedId = null"><X :size="16" :stroke-width="1.5" /></button>
        </div>
        <label class="slider">
          <span>大小</span>
          <input type="range" :min="SCALE_MIN" :max="SCALE_MAX" step="0.01" :value="studio.selected.scale" @input="onScale" />
          <b class="num">{{ studio.selected.scale.toFixed(2) }}</b>
        </label>
        <label class="slider">
          <span>旋转</span>
          <input type="range" min="-45" max="45" step="1" :value="studio.selected.rotation" @input="onRotate" />
          <b class="num">{{ studio.selected.rotation }}°</b>
        </label>
        <div class="sel-acts">
          <button class="act" @click="studio.bringToFront()"><BringToFront :size="18" :stroke-width="1.4" />置顶</button>
          <button class="act" @click="studio.sendToBack()"><SendToBack :size="18" :stroke-width="1.4" />置底</button>
          <button class="act" :class="{ on: studio.anchorId === studio.selectedId }" @click="studio.setAnchor()">
            <Crown :size="18" :stroke-width="1.4" />主角
          </button>
          <button class="act danger" @click="studio.selectedId && studio.removeFromCanvas(studio.selectedId)">
            <Trash2 :size="18" :stroke-width="1.4" />移除
          </button>
        </div>
      </div>
      <div v-else key="idle" class="dock idle">
        <button class="btn btn-ink pick" @click="pickerOpen = true"><Shirt :size="16" :stroke-width="1.5" />选衣</button>
        <button class="act" :disabled="!studio.placed.length" @click="studio.autoLayout()">
          <LayoutTemplate :size="18" :stroke-width="1.4" />排版
        </button>
        <button class="act" :disabled="!studio.placed.length" @click="studio.saveCurrent()">
          <BookmarkPlus :size="18" :stroke-width="1.4" />收藏
        </button>
        <button class="act" :disabled="!studio.placed.length || exporting" @click="exportPng">
          <Loader2 v-if="exporting" :size="18" class="spin" /><Share v-else :size="18" :stroke-width="1.4" />画报
        </button>
      </div>
    </Transition>

    <section class="sec">
      <ColorStrip :colors="studio.evaluation?.color_breakdown" :height="6" />
    </section>

    <section class="sec card diag-card">
      <DiagnosisPanel compact />
    </section>

    <section class="sec">
      <span class="eyebrow">已保存画册</span>
      <OutfitAlbum />
    </section>

    <BottomSheet :open="pickerOpen" title="选衣" subtitle="点按放上 / 移出画布" height="tall" @close="pickerOpen = false">
      <ItemPicker :columns="3" scroll-chips />
      <template #footer>
        <button class="btn btn-ink btn-block btn-lg" @click="pickerOpen = false">完成 · 已选 {{ studio.placed.length }} 件</button>
      </template>
    </BottomSheet>

    <BottomSheet :open="briefOpen" title="定制条件" height="auto" @close="briefOpen = false">
      <RouteControls compact />
    </BottomSheet>
  </div>
</template>

<style scoped>
.m-page {
  position: absolute;
  inset: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: calc(10px + var(--safe-t)) 16px 28px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.m-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
}
.title {
  margin: 2px 0 0;
  font-size: 30px;
  line-height: 1;
}
.routes {
  display: flex;
  gap: 6px;
  overflow-x: auto;
  scrollbar-width: none;
  margin: 0 -16px;
  padding: 2px 16px;
  scroll-snap-type: x proximity;
}
.routes::-webkit-scrollbar {
  display: none;
}
.routes > * {
  scroll-snap-align: start;
}
.gen {
  flex: none;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 44px;
  padding: 0 16px;
  border-radius: 999px;
  background: var(--cocoa);
  color: #f6efe6;
  font-size: 13px;
  font-weight: 500;
}
.brief {
  flex: none;
  width: 44px;
  height: 44px;
  border: 1px solid var(--line);
  background: var(--white);
}
.canvas-wrap {
  position: relative;
}
.score-chip {
  position: absolute;
  right: 10px;
  bottom: 10px;
  z-index: 900;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 34px;
  padding: 0 12px;
  border-radius: 999px;
  background: rgba(20, 19, 18, 0.88);
  color: var(--paper);
  font-size: 19px;
  pointer-events: none;
}
.dock {
  border-radius: var(--r-lg);
  background: var(--white);
  border: 1px solid var(--line);
  padding: 8px;
}
.dock.idle {
  display: grid;
  grid-template-columns: 1.4fr 1fr 1fr 1fr;
  gap: 4px;
  align-items: center;
}
.pick {
  height: 48px;
  font-size: 14px;
}
.act {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 3px;
  height: 48px;
  border-radius: var(--r-md);
  font-size: 10.5px;
  color: var(--ink-2);
  transition: background 0.15s;
}
.act:active:not(:disabled) {
  background: rgba(20, 19, 18, 0.05);
}
.act.on {
  color: var(--cocoa);
  background: var(--gold-soft);
}
.act.danger {
  color: var(--warn);
}
.dock.sel {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 6px 12px 8px;
}
.dock-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.sel-name {
  font-size: 12.5px;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.slider {
  display: grid;
  grid-template-columns: 34px 1fr 44px;
  align-items: center;
  gap: 10px;
  font-size: 11.5px;
  color: var(--ink-3);
  height: 34px;
}
.slider b {
  font-weight: 500;
  font-size: 11px;
  color: var(--ink);
  text-align: right;
}
.slider input {
  -webkit-appearance: none;
  appearance: none;
  width: 100%;
  height: 2px;
  border-radius: 2px;
  background: var(--line-2);
  outline: none;
}
.slider input::-webkit-slider-thumb {
  -webkit-appearance: none;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--white);
  border: 1px solid var(--line-2);
  box-shadow: 0 2px 6px rgba(20, 19, 18, 0.2);
}
.slider input::-moz-range-thumb {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--white);
  border: 1px solid var(--line-2);
  box-shadow: 0 2px 6px rgba(20, 19, 18, 0.2);
}
.sel-acts {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 4px;
}
.sec {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.diag-card {
  padding: 16px;
}
</style>
