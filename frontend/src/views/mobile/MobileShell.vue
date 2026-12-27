<script setup lang="ts">
import { computed } from 'vue'
import { Archive, ChevronLeft, Eye, Monitor, Shirt, User } from 'lucide-vue-next'
import MTodayView from './MTodayView.vue'
import MCriticView from './MCriticView.vue'
import MWardrobeView from './MWardrobeView.vue'
import MMeView from './MMeView.vue'
import MShareView from './MShareView.vue'
import MWishlistView from './MWishlistView.vue'
import MAdvisorView from './MAdvisorView.vue'
import LlmCenter from '@/components/llm/LlmCenter.vue'
import ProfilePanel from '@/components/profile/ProfilePanel.vue'
import OnboardingWizard from '@/components/onboarding/OnboardingWizard.vue'
import MuseBundleModal from '@/components/muse/MuseBundleModal.vue'
import { useUiStore, type MobileTab } from '@/stores/ui'
import { useStudioStore } from '@/stores/studio'
import { useSessionStore } from '@/stores/session'
import { useLlmStore } from '@/stores/llm'

const ui = useUiStore()
const studio = useStudioStore()
const session = useSessionStore()
const llm = useLlmStore()

const TABS: { key: MobileTab; label: string; icon: typeof Shirt; accent?: boolean }[] = [
  { key: 'today', label: '今日', icon: Shirt },
  { key: 'critic', label: '验收', icon: Eye, accent: true },
  { key: 'wardrobe', label: '衣橱', icon: Archive },
  { key: 'me', label: '我的', icon: User },
]
const VIEWS = { today: MTodayView, critic: MCriticView, wardrobe: MWardrobeView, me: MMeView }
const current = computed(() => VIEWS[ui.mobileTab])

const overlayTitle = computed(() => {
  const map: Record<string, string> = {
    llm: '国模接口配置',
    profile: '体态档案',
    wishlist: '待购推演清单',
    advisor: '国模 AI 顾问',
    onboarding: '30 秒定制风格卡',
    muse: 'Muse 纯图 JSON 套件',
  }
  return ui.mobileOverlay ? map[ui.mobileOverlay] || '' : ''
})

async function switchPrivate() {
  const ok = await session.requestPrivateMode()
  if (ok && !studio.wardrobe.length) {
    await studio.bootstrap()
    llm.load()
  }
}

function onOnboardingDone() {
  ui.mobileOverlay = null
  ui.mobileTab = 'critic'
}
</script>

<template>
  <div class="m-root" :class="{ framed: ui.framed }">
    <aside v-if="ui.framed" class="frame-side">
      <span class="eyebrow">Fitforge Mobile · Preview</span>
      <h2 class="serif side-t">{{ session.isDemo ? '对外推广手机端' : '私人手机端预览' }}</h2>
      <p class="muted">
        {{
          session.isDemo
            ? '公开推广模式已隔离所有私人照片、体态档案与 API 密钥，零隐私风险。'
            : '完整触控交互：单指拖拽、双指缩放旋转、拍照试穿验收与打卡日历。'
        }}
      </p>
      <template v-if="!session.isDemo">
        <code v-for="u in studio.health?.lan_urls ?? []" :key="u" class="num lan">{{ u }}</code>
      </template>
      <button class="btn btn-line" @click="ui.setShell('desktop')">
        <Monitor :size="14" :stroke-width="1.5" />返回桌面视图
      </button>
    </aside>

    <div class="device">
      <div class="m-app">
        <!-- Read-only QR Share View (/m/r/:id) -->
        <MShareView v-if="session.shareCritiqueId" :critique-id="session.shareCritiqueId" />

        <!-- Normal Mobile Shell -->
        <template v-else>
          <header class="mode-bar">
            <span class="brand">FITFORGE</span>
            <div v-if="!session.serverInfo.public_demo_only" class="mode-pill">
              <button :class="{ on: session.isDemo }" @click="session.enterDemo()">推广体验</button>
              <button :class="{ on: !session.isDemo }" @click="switchPrivate">私人衣橱</button>
            </div>
            <span v-else class="badge gold">公开体验版</span>
          </header>

          <main class="m-content">
            <KeepAlive>
              <component :is="current" :key="ui.mobileTab" />
            </KeepAlive>
          </main>

          <nav class="tabbar" role="tablist">
            <button
              v-for="t in TABS"
              :key="t.key"
              class="tb"
              role="tab"
              :class="{ on: ui.mobileTab === t.key, accent: t.accent }"
              :aria-selected="ui.mobileTab === t.key"
              @click="ui.mobileTab = t.key"
            >
              <span class="tb-ic">
                <component :is="t.icon" :size="20" :stroke-width="ui.mobileTab === t.key ? 1.85 : 1.4" />
              </span>
              <span>{{ t.label }}</span>
            </button>
          </nav>

          <Transition name="push">
            <section v-if="ui.mobileOverlay" class="overlay">
              <header class="ov-head">
                <button class="icon-btn" aria-label="返回" @click="ui.mobileOverlay = null">
                  <ChevronLeft :size="20" :stroke-width="1.5" />
                </button>
                <h2 class="h-section">{{ overlayTitle }}</h2>
                <span style="width: 34px" />
              </header>
              <div class="ov-body" :class="{ flush: ui.mobileOverlay === 'wishlist' || ui.mobileOverlay === 'advisor' }">
                <LlmCenter v-if="ui.mobileOverlay === 'llm'" mobile />
                <ProfilePanel v-else-if="ui.mobileOverlay === 'profile'" mobile />
                <MWishlistView v-else-if="ui.mobileOverlay === 'wishlist'" />
                <MAdvisorView v-else-if="ui.mobileOverlay === 'advisor'" />
                <OnboardingWizard v-else-if="ui.mobileOverlay === 'onboarding'" @done="onOnboardingDone" />
                <MuseBundleModal v-else-if="ui.mobileOverlay === 'muse'" />
              </div>
            </section>
          </Transition>
        </template>

        <div id="sheet-root" />
      </div>
    </div>
  </div>
</template>

<style scoped>
.m-root {
  height: 100vh;
  height: 100dvh;
  background: var(--paper);
}
.device {
  height: 100%;
}
.m-app {
  position: relative;
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  background: var(--paper);
}
.mode-bar {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: calc(8px + var(--safe-t)) 16px 8px;
  border-bottom: 1px solid var(--line);
  background: rgba(246, 244, 239, 0.9);
  z-index: 30;
}
.brand {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.28em;
}
.mode-pill {
  display: flex;
  padding: 2px;
  border-radius: 999px;
  background: rgba(20, 19, 18, 0.06);
}
.mode-pill button {
  height: 24px;
  padding: 0 10px;
  border-radius: 999px;
  font-size: 11px;
  color: var(--ink-3);
}
.mode-pill button.on {
  background: var(--white);
  color: var(--ink);
  font-weight: 500;
  box-shadow: 0 1px 3px rgba(20, 19, 18, 0.1);
}
.m-content {
  flex: 1;
  min-height: 0;
  position: relative;
}
.tabbar {
  flex: none;
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  height: calc(var(--tabbar-h) + var(--safe-b));
  padding-bottom: var(--safe-b);
  background: rgba(246, 244, 239, 0.92);
  backdrop-filter: saturate(1.4) blur(18px);
  -webkit-backdrop-filter: saturate(1.4) blur(18px);
  border-top: 1px solid var(--line);
  z-index: 40;
}
.tb {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  font-size: 10.5px;
  letter-spacing: 0.04em;
  color: var(--ink-4);
  transition: color 0.2s var(--ease);
}
.tb-ic {
  display: grid;
  place-items: center;
  width: 34px;
  height: 26px;
  border-radius: 999px;
}
.tb.accent .tb-ic {
  background: var(--gold-soft);
  color: var(--cocoa);
}
.tb.accent.on .tb-ic {
  background: var(--cocoa);
  color: #f6efe6;
}
.tb.on {
  color: var(--ink);
  font-weight: 600;
}
.overlay {
  position: absolute;
  inset: 0;
  z-index: 70;
  display: flex;
  flex-direction: column;
  background: var(--paper);
}
.ov-head {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: calc(8px + var(--safe-t)) 10px 8px;
  border-bottom: 1px solid var(--line);
}
.ov-body {
  flex: 1;
  overflow-y: auto;
  padding: 16px 16px calc(24px + var(--safe-b));
  position: relative;
}
.ov-body.flush {
  padding: 0;
  overflow: hidden;
}
.push-enter-active,
.push-leave-active {
  transition: transform 0.38s var(--ease-spring);
}
.push-enter-from,
.push-leave-to {
  transform: translateX(100%);
}
#sheet-root {
  position: absolute;
  inset: 0;
  z-index: 90;
  pointer-events: none;
}

/* ── desktop preview frame ── */
.m-root.framed {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 64px;
  background:
    radial-gradient(60% 50% at 70% 40%, rgba(155, 119, 72, 0.08), transparent 70%),
    var(--paper-2);
}
.framed .device {
  width: 392px;
  height: min(852px, calc(100vh - 48px));
  padding: 11px;
  border-radius: 54px;
  background: #121110;
  box-shadow:
    0 0 0 1px rgba(255, 255, 255, 0.06) inset,
    0 50px 100px -40px rgba(20, 19, 18, 0.55),
    0 20px 40px -20px rgba(20, 19, 18, 0.35);
}
.framed .m-app {
  border-radius: 44px;
  --safe-t: 34px;
  --safe-b: 18px;
}
.framed .m-app::before {
  content: '';
  position: absolute;
  top: 10px;
  left: 50%;
  width: 104px;
  height: 30px;
  transform: translateX(-50%);
  border-radius: 20px;
  background: #121110;
  z-index: 200;
  pointer-events: none;
}
.frame-side {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-width: 280px;
}
.side-t {
  margin: 0;
  font-size: 38px;
  line-height: 1.05;
}
.frame-side p {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
}
.lan {
  font-size: 12.5px;
  padding: 7px 12px;
  border-radius: var(--r-sm);
  background: var(--white);
  border: 1px solid var(--line);
}
.frame-side .btn {
  align-self: flex-start;
  margin-top: 8px;
}
@media (max-width: 1000px) {
  .frame-side {
    display: none;
  }
}
</style>
