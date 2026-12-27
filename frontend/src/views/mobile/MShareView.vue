<script setup lang="ts">
import { onMounted, watch } from 'vue'
import { Loader2, Sparkles } from 'lucide-vue-next'
import CritiqueCard from '@/components/critic/CritiqueCard.vue'
import { useCriticStore } from '@/stores/critic'
import { useSessionStore } from '@/stores/session'
import { useUiStore } from '@/stores/ui'

const props = defineProps<{ critiqueId: string }>()
const critic = useCriticStore()
const session = useSessionStore()
const ui = useUiStore()

onMounted(() => critic.loadShareCritique(props.critiqueId))
watch(() => props.critiqueId, (id) => id && critic.loadShareCritique(id))

function tryMyself() {
  session.exitShareToDemo()
  ui.mobileTab = 'today'
  ui.mobileOverlay = 'onboarding'
}
</script>

<template>
  <div class="share-page">
    <header class="s-head">
      <span class="eyebrow">FITFORGE · 验收报告分享</span>
      <button class="btn btn-ink btn-sm" @click="tryMyself">我也要测</button>
    </header>

    <div v-if="critic.shareLoading" class="empty">
      <Loader2 :size="24" class="spin" />
      <p>正在调取验收报告…</p>
    </div>

    <div v-else-if="critic.shareError" class="empty card">
      <p>{{ critic.shareError }}</p>
      <button class="btn btn-ink" @click="tryMyself">体验 10 秒视觉验收</button>
    </div>

    <CritiqueCard
      v-else-if="critic.shareResult"
      :critique="critic.shareResult"
      :title="`Fitforge 验收报告 #${critiqueId}`"
      readonly
    />

    <footer class="promo-bar">
      <button class="btn btn-gold btn-lg btn-block" @click="tryMyself">
        <Sparkles :size="16" />我也来 10 秒测一套 · 免费生成风格卡
      </button>
    </footer>
  </div>
</template>

<style scoped>
.share-page {
  position: absolute;
  inset: 0;
  overflow-y: auto;
  padding: calc(12px + var(--safe-t)) 16px calc(92px + var(--safe-b));
  display: flex;
  flex-direction: column;
  gap: 14px;
  background: var(--paper);
}
.s-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.promo-bar {
  position: fixed;
  left: 16px;
  right: 16px;
  bottom: calc(14px + var(--safe-b));
  z-index: 60;
}
</style>
