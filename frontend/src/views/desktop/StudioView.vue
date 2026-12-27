<script setup lang="ts">
import { computed, ref } from 'vue'
import { CalendarCheck2, Camera, Eye, Loader2, MessagesSquare, ScrollText, X } from 'lucide-vue-next'
import RouteControls from '@/components/studio/RouteControls.vue'
import RouteCard from '@/components/studio/RouteCard.vue'
import ItemPicker from '@/components/studio/ItemPicker.vue'
import OutfitCanvas from '@/components/studio/OutfitCanvas.vue'
import CanvasToolbar from '@/components/studio/CanvasToolbar.vue'
import DiagnosisPanel from '@/components/studio/DiagnosisPanel.vue'
import StylistChat from '@/components/studio/StylistChat.vue'
import OutfitAlbum from '@/components/studio/OutfitAlbum.vue'
import ColorStrip from '@/components/common/ColorStrip.vue'
import ModalDialog from '@/components/common/ModalDialog.vue'
import CritiqueCard from '@/components/critic/CritiqueCard.vue'
import DailyPanel from '@/components/daily/DailyPanel.vue'
import { useStudioStore } from '@/stores/studio'
import { useCriticStore } from '@/stores/critic'
import { useUiStore } from '@/stores/ui'
import { fileToJpegBase64 } from '@/utils/critique'

const studio = useStudioStore()
const critic = useCriticStore()
const ui = useUiStore()
const mode = ref<'rules' | 'critic' | 'ai'>('critic')
const dailyOpen = ref(false)
const tryonInput = ref<HTMLInputElement | null>(null)

const modeIdx = computed(() => (mode.value === 'rules' ? 0 : mode.value === 'critic' ? 1 : 2))

async function runCanvasCritique() {
  mode.value = 'critic'
  await critic.reviewPrivate({
    item_ids: studio.placed.map((p) => p.item_id),
    weather: studio.weather,
    occasion: studio.occasion,
    locked_item_ids: studio.anchorId ? [studio.anchorId] : [],
  })
}

async function onApplyFix(ids: string[]) {
  const ok = await studio.loadIds(ids, studio.lookTitle || '专家一刀改方案')
  if (ok) {
    ui.toast('已应用修改方案，正在复验…', 'success')
    await runCanvasCritique()
  }
}

async function onMoreFixes() {
  await critic.fetchRepairs({
    item_ids: studio.placed.map((p) => p.item_id),
    weather: studio.weather,
    locked_item_ids: studio.anchorId ? [studio.anchorId] : [],
    allow_wishlist: studio.includeWishlist,
  })
}

async function onPickTryon(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0]
  if (!f) return
  try {
    critic.setTryonPhoto(await fileToJpegBase64(f))
    ui.toast('已附试穿实拍图，点「一键视觉验收」开始诊断', 'success')
  } catch (err) {
    ui.toast((err as Error).message, 'error')
  } finally {
    if (tryonInput.value) tryonInput.value.value = ''
  }
}
</script>

<template>
  <div class="studio">
    <!-- ── left: routes + picker ── -->
    <aside class="col left">
      <section class="sec">
        <div class="sec-head">
          <span class="eyebrow">Atelier Brief</span>
          <h2 class="h-section">今日定制</h2>
        </div>
        <RouteControls />
      </section>

      <TransitionGroup v-if="studio.recommendations.length" tag="section" name="list" class="routes">
        <RouteCard
          v-for="r in studio.recommendations"
          :key="r.tier"
          :rec="r"
          :active="studio.activeTier === r.tier"
          @select="studio.loadRecommendation(r)"
        />
      </TransitionGroup>

      <hr class="hairline" />

      <section class="sec">
        <div class="sec-head">
          <span class="eyebrow">Wardrobe</span>
          <h2 class="h-section">选衣器</h2>
        </div>
        <ItemPicker :columns="3" />
      </section>
    </aside>

    <!-- ── center: stage ── -->
    <section class="col center">
      <div class="stage-head">
        <input v-model="studio.lookTitle" class="look-title serif" placeholder="Untitled Look" aria-label="造型标题" />
        <button class="btn btn-gold btn-sm" :disabled="critic.reviewing || !studio.placed.length" @click="runCanvasCritique">
          <Loader2 v-if="critic.reviewing" :size="13" class="spin" />
          <Eye v-else :size="13" />视觉验收
        </button>
        <button class="btn btn-line btn-sm" @click="dailyOpen = true">
          <CalendarCheck2 :size="13" />打卡 / 日历
        </button>
        <span class="num count">{{ studio.placed.length }} PIECES</span>
      </div>
      <CanvasToolbar />
      <div class="stage">
        <div class="canvas-box">
          <OutfitCanvas />
        </div>
      </div>
      <div class="strip-row">
        <span class="eyebrow">实穿色卡</span>
        <ColorStrip :colors="studio.evaluation?.color_breakdown" :height="5" />
      </div>
      <div class="album-row">
        <span class="eyebrow">已保存画册 · {{ studio.outfits.length }}</span>
        <OutfitAlbum />
      </div>
    </section>

    <!-- ── right: rules / visual critic / AI ── -->
    <aside class="col right">
      <div class="mode">
        <button :class="{ on: mode === 'rules' }" @click="mode = 'rules'">
          <ScrollText :size="13" :stroke-width="1.5" />规则
        </button>
        <button :class="{ on: mode === 'critic' }" @click="mode = 'critic'">
          <Eye :size="13" :stroke-width="1.6" />视觉验收
        </button>
        <button :class="{ on: mode === 'ai' }" @click="mode = 'ai'">
          <MessagesSquare :size="13" :stroke-width="1.5" />AI 顾问
        </button>
        <span class="ink" :style="{ transform: `translateX(${modeIdx * 100}%)` }" />
      </div>
      <div class="r-body">
        <Transition name="view" mode="out-in">
          <div v-if="mode === 'rules'" key="rules" class="pane scroll">
            <DiagnosisPanel />
          </div>
          <div v-else-if="mode === 'critic'" key="critic" class="pane scroll critic-pane">
            <div class="critic-ctrl">
              <label class="vlm-chk">
                <input v-model="critic.useVlm" type="checkbox" />
                <span>优先国产 VLM 看图</span>
              </label>
              <div class="c-btns">
                <button class="btn btn-ink btn-sm flex1" :disabled="critic.reviewing" @click="runCanvasCritique">
                  <Loader2 v-if="critic.reviewing" :size="13" class="spin" />
                  <Eye v-else :size="13" />一键视觉验收
                </button>
                <button class="btn btn-line btn-sm" title="上传实穿照辅助看图" @click="tryonInput?.click()">
                  <Camera :size="13" />试穿照
                </button>
                <input ref="tryonInput" type="file" accept="image/*" hidden @change="onPickTryon" />
              </div>
              <div v-if="critic.tryonPreview" class="tryon-bar">
                <img :src="critic.tryonPreview" alt="试穿照" />
                <span class="muted">已附加实穿照片</span>
                <button class="icon-btn" @click="critic.setTryonPhoto(null)"><X :size="13" /></button>
              </div>
            </div>

            <CritiqueCard
              v-if="critic.result"
              :critique="critic.result"
              :placements="studio.placed"
              :item-by-id="studio.itemById"
              :fix-options="critic.fixOptions"
              :fixing="critic.fixing"
              :title="studio.lookTitle || 'Fitforge 视觉验收'"
              compact
              @apply-fix="onApplyFix"
              @request-more-fixes="onMoreFixes"
            />
            <div v-else class="empty">
              <Eye :size="24" :stroke-width="1.2" />
              <p>点上方「一键视觉验收」，获取五维雷达、C1–C5 红点定位、参考解剖图对标与 Before → After 改法。</p>
            </div>
          </div>
          <div v-else key="ai" class="pane chat-pane">
            <StylistChat @configure="ui.desktopTab = 'llm'" />
          </div>
        </Transition>
      </div>
    </aside>

    <ModalDialog :open="dailyOpen" title="今日打卡 · 穿搭日历 · 脏衣篮" :width="540" @close="dailyOpen = false">
      <DailyPanel @loaded-formula="dailyOpen = false" />
    </ModalDialog>
  </div>
</template>

<style scoped>
.studio {
  display: grid;
  grid-template-columns: 310px minmax(0, 1fr) 390px;
  height: calc(100vh - var(--topbar-h));
}
.col {
  min-height: 0;
  overflow-y: auto;
}
.left {
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding: 20px 18px 28px 20px;
  border-right: 1px solid var(--line);
}
.sec {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.sec-head {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.routes {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.list-enter-active {
  transition: all 0.4s var(--ease);
}
.list-enter-from {
  opacity: 0;
  transform: translateY(8px);
}
.center {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 16px 28px 16px;
  overflow: hidden;
}
.stage-head {
  display: flex;
  align-items: center;
  gap: 10px;
}
.look-title {
  flex: 1;
  min-width: 0;
  border: 0;
  outline: none;
  background: transparent;
  font-size: 26px;
  font-style: italic;
  color: var(--ink);
  padding: 0;
}
.look-title::placeholder {
  color: var(--ink-4);
}
.count {
  font-size: 10.5px;
  letter-spacing: 0.14em;
  color: var(--ink-3);
}
.stage {
  flex: 1;
  min-height: 0;
  display: grid;
  place-items: center;
}
.canvas-box {
  height: 100%;
  max-height: 100%;
  aspect-ratio: 3 / 4;
  max-width: 100%;
  display: flex;
  align-items: center;
}
.strip-row {
  display: grid;
  grid-template-columns: 80px 1fr;
  align-items: start;
  gap: 12px;
}
.album-row {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.right {
  display: flex;
  flex-direction: column;
  border-left: 1px solid var(--line);
  overflow: hidden;
  background: rgba(255, 255, 255, 0.35);
}
.mode {
  position: relative;
  flex: none;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  border-bottom: 1px solid var(--line);
}
.mode button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  height: 46px;
  font-size: 12.5px;
  color: var(--ink-3);
  transition: color 0.2s;
}
.mode button.on {
  color: var(--ink);
  font-weight: 600;
}
.mode .ink {
  position: absolute;
  left: 0;
  bottom: -1px;
  width: 33.3333%;
  height: 1.5px;
  background: var(--ink);
  transition: transform 0.36s var(--ease-spring);
}
.r-body {
  flex: 1;
  min-height: 0;
  position: relative;
}
.pane {
  position: absolute;
  inset: 0;
  padding: 16px;
}
.pane.scroll {
  overflow-y: auto;
}
.critic-pane {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.critic-ctrl {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px 12px;
  border-radius: var(--r-md);
  background: var(--white);
  border: 1px solid var(--line);
}
.vlm-chk {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--ink-2);
  cursor: pointer;
}
.c-btns {
  display: flex;
  gap: 6px;
}
.flex1 {
  flex: 1;
}
.tryon-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 11.5px;
}
.tryon-bar img {
  width: 28px;
  height: 36px;
  border-radius: 4px;
  object-fit: cover;
}
.tryon-bar span {
  flex: 1;
}
.chat-pane {
  padding: 14px 16px 16px;
  display: flex;
  flex-direction: column;
}
@media (max-width: 1180px) {
  .studio {
    grid-template-columns: 270px minmax(0, 1fr) 340px;
  }
  .center {
    padding: 14px 16px;
  }
}
</style>
