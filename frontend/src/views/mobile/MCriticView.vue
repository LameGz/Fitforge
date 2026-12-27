<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Camera, Eye, Loader2, Sparkles, X } from 'lucide-vue-next'
import CritiqueCard from '@/components/critic/CritiqueCard.vue'
import { useSessionStore } from '@/stores/session'
import { useCriticStore } from '@/stores/critic'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'
import { fileToJpegBase64 } from '@/utils/critique'

const session = useSessionStore()
const critic = useCriticStore()
const studio = useStudioStore()
const ui = useUiStore()
const fileInput = ref<HTMLInputElement | null>(null)

onMounted(() => {
  if (session.isDemo && !critic.result) {
    critic.runDemoCritique()
  }
})

const currentPlacements = computed(() => (session.isDemo ? critic.demoPlacements : studio.placed))
const currentItemById = computed(() => (session.isDemo ? critic.demoItemById : studio.itemById))
const currentTitle = computed(() =>
  session.isDemo ? `${critic.activeArchetype?.label || 'Fitforge'} · 视觉验收` : studio.lookTitle || '今日穿搭视觉验收',
)

async function onPickTryon(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0]
  if (!f) return
  try {
    const dataUrl = await fileToJpegBase64(f)
    critic.setTryonPhoto(dataUrl)
    ui.toast('已载入试穿照片，点「立刻视觉验收」开始诊断', 'success')
  } catch (err) {
    ui.toast((err as Error).message, 'error')
  } finally {
    if (fileInput.value) fileInput.value.value = ''
  }
}

async function runAudit() {
  if (session.isDemo) {
    await critic.runDemoCritique()
  } else {
    await critic.reviewPrivate({
      item_ids: studio.placed.map((p) => p.item_id),
      weather: studio.weather,
      occasion: studio.occasion,
      locked_item_ids: studio.anchorId ? [studio.anchorId] : [],
    })
  }
}

async function onApplyFix(itemIds: string[]) {
  if (session.isDemo) {
    critic.applyAfterToDemo()
    return
  }
  const ok = await studio.loadIds(itemIds, studio.lookTitle || '专家改后方案')
  if (ok) {
    ui.toast('已将修改方案载入画布，正在复验…', 'success')
    await critic.reviewPrivate({
      item_ids: studio.placed.map((p) => p.item_id),
      weather: studio.weather,
      occasion: studio.occasion,
    })
  }
}

async function onRequestMoreFixes() {
  if (session.isDemo) {
    ui.toast('公开演示模式内置主推一刀改方案，解锁私人衣橱后支持全衣橱 Top-3 单件寻优')
    return
  }
  await critic.fetchRepairs({
    item_ids: studio.placed.map((p) => p.item_id),
    weather: studio.weather,
    locked_item_ids: studio.anchorId ? [studio.anchorId] : [],
    allow_wishlist: studio.includeWishlist,
  })
}
</script>

<template>
  <div class="m-page">
    <header class="m-head">
      <div>
        <span class="eyebrow">Visual Critic · 验收专家</span>
        <h1 class="serif title">毒舌验收台</h1>
      </div>
      <span class="badge" :class="session.isDemo ? 'gold' : 'ok'">
        {{ session.isDemo ? '公开体验' : '私人衣橱' }}
      </span>
    </header>

    <!-- Action Bar -->
    <section class="card ctrl">
      <div v-if="session.isDemo" class="chip-row scroll">
        <button
          v-for="a in critic.archetypes"
          :key="a.archetype_id"
          class="chip"
          :class="{ on: critic.activeArchetypeId === a.archetype_id }"
          @click="critic.selectArchetype(a.archetype_id)"
        >
          {{ a.label }}
        </button>
      </div>

      <div v-else class="priv-row">
        <label class="toggle">
          <input v-model="critic.useVlm" type="checkbox" />
          <span>启用国产 VLM 真看图</span>
        </label>
        <span class="num muted">画布 {{ studio.placed.length }} 件</span>
      </div>

      <div v-if="critic.tryonPreview" class="tryon-pill">
        <img :src="critic.tryonPreview" alt="试穿照预览" />
        <span class="muted">已附镜前实拍图</span>
        <button class="icon-btn" aria-label="清除照片" @click="critic.setTryonPhoto(null)">
          <X :size="14" />
        </button>
      </div>

      <div class="btns">
        <button class="btn btn-ink flex1" :disabled="critic.reviewing" @click="runAudit">
          <Loader2 v-if="critic.reviewing" :size="15" class="spin" />
          <Eye v-else :size="15" :stroke-width="1.75" />
          {{ critic.reviewing ? '视觉验收中…' : '立刻视觉验收' }}
        </button>
        <button v-if="!session.isDemo" class="btn btn-line" @click="fileInput?.click()">
          <Camera :size="15" />拍试穿照
        </button>
        <input
          ref="fileInput"
          type="file"
          accept="image/*"
          capture="environment"
          hidden
          @change="onPickTryon"
        />
      </div>
    </section>

    <CritiqueCard
      v-if="critic.result"
      :critique="critic.result"
      :placements="currentPlacements"
      :item-by-id="currentItemById"
      :fix-options="critic.fixOptions"
      :fixing="critic.fixing"
      :title="currentTitle"
      compact
      @apply-fix="onApplyFix"
      @request-more-fixes="onRequestMoreFixes"
    />

    <div v-else class="empty card">
      <Sparkles :size="26" :stroke-width="1.2" />
      <p>点上方「立刻视觉验收」，获取五维雷达、C1–C5 红点定位与一刀改方案。</p>
    </div>
  </div>
</template>

<style scoped>
.m-page {
  position: absolute;
  inset: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 12px 16px 32px;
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
.ctrl {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.priv-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12.5px;
}
.toggle {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
}
.tryon-pill {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 6px 8px;
  border-radius: var(--r-sm);
  background: var(--paper);
  font-size: 12px;
}
.tryon-pill img {
  width: 34px;
  height: 44px;
  object-fit: cover;
  border-radius: 4px;
}
.tryon-pill span {
  flex: 1;
}
.btns {
  display: flex;
  gap: 8px;
}
.flex1 {
  flex: 1;
}
</style>
