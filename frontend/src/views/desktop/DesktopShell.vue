<script setup lang="ts">
import { computed, ref } from 'vue'
import { Check, Copy, Lock, Package, Plus, Smartphone, Unlock, Wifi } from 'lucide-vue-next'
import WeatherPill from '@/components/common/WeatherPill.vue'
import ModalDialog from '@/components/common/ModalDialog.vue'
import UploadForm from '@/components/wardrobe/UploadForm.vue'
import MuseBundleModal from '@/components/muse/MuseBundleModal.vue'
import StudioView from './StudioView.vue'
import WardrobeView from './WardrobeView.vue'
import WishlistView from './WishlistView.vue'
import ProfileView from './ProfileView.vue'
import LlmView from './LlmView.vue'
import { useUiStore, type DesktopTab } from '@/stores/ui'
import { useStudioStore } from '@/stores/studio'
import { useSessionStore } from '@/stores/session'
import { useLlmStore } from '@/stores/llm'
import { copyText } from '@/utils/catalog'

const ui = useUiStore()
const studio = useStudioStore()
const session = useSessionStore()
const llm = useLlmStore()
const uploadOpen = ref(false)
const lanOpen = ref(false)
const copied = ref('')

const TABS: { key: DesktopTab; label: string }[] = [
  { key: 'studio', label: '工作台' },
  { key: 'wardrobe', label: '衣橱' },
  { key: 'wishlist', label: '添置' },
  { key: 'profile', label: '体态' },
  { key: 'llm', label: '国模 API' },
]
const VIEWS = { studio: StudioView, wardrobe: WardrobeView, wishlist: WishlistView, profile: ProfileView, llm: LlmView }
const current = computed(() => VIEWS[ui.desktopTab])
const lan = computed(() => studio.health?.lan_urls ?? [])
const llmDot = computed(() => studio.health?.llm_ready?.chat)

async function copy(u: string) {
  if (await copyText(u)) {
    copied.value = u
    ui.toast('已复制，手机浏览器打开即进入手机端')
    setTimeout(() => (copied.value = ''), 1500)
  }
}

function openPromoMobile() {
  session.enterDemo()
  ui.setShell('mobile')
}

async function unlockPrivate() {
  const ok = await session.requestPrivateMode()
  if (ok && !studio.wardrobe.length) {
    await studio.bootstrap()
    llm.load()
  }
}
</script>

<template>
  <div class="d-app">
    <header class="topbar">
      <div class="brand" role="button" tabindex="0" @click="ui.desktopTab = 'studio'">
        <span class="mono-mark serif">F</span>
        <span class="word">FITFORGE</span>
      </div>

      <nav v-if="!session.isDemo" class="tabs" role="tablist">
        <button
          v-for="t in TABS"
          :key="t.key"
          class="tab"
          role="tab"
          :class="{ on: ui.desktopTab === t.key }"
          :aria-selected="ui.desktopTab === t.key"
          @click="ui.desktopTab = t.key"
        >
          {{ t.label }}
          <i v-if="t.key === 'llm'" class="dot" :class="{ ok: llmDot }" />
        </button>
      </nav>
      <div v-else class="demo-banner">
        <span class="badge gold">公开推广演示模式 · 零私人数据</span>
      </div>

      <div class="right">
        <WeatherPill v-if="!session.isDemo" />
        <button class="btn btn-line btn-sm" title="导出 Muse 纯图片 JSON 套件" @click="ui.museModalOpen = true">
          <Package :size="14" :stroke-width="1.6" />Muse 套件
        </button>

        <div v-if="!session.isDemo" class="lan" @mouseleave="lanOpen = false">
          <button class="icon-btn" :class="{ on: lanOpen }" title="手机局域网直连" @click="lanOpen = !lanOpen">
            <Wifi :size="16" :stroke-width="1.5" />
          </button>
          <Transition name="fade">
            <div v-if="lanOpen" class="lan-pop">
              <span class="eyebrow">手机局域网直连</span>
              <p class="muted lp-sub">同一 Wi-Fi 下用手机浏览器打开，自动进入手机端，可「添加到主屏幕」作为 App。</p>
              <div v-for="u in lan" :key="u" class="lp-row">
                <code class="num">{{ u }}</code>
                <button class="icon-btn" aria-label="复制" @click="copy(u)">
                  <Check v-if="copied === u" :size="14" :stroke-width="1.75" /><Copy v-else :size="14" :stroke-width="1.5" />
                </button>
              </div>
              <p v-if="!lan.length" class="muted lp-sub">未检测到局域网地址</p>
            </div>
          </Transition>
        </div>

        <div class="switch" role="group" aria-label="视图切换">
          <button :class="{ on: ui.shell === 'desktop' }" @click="ui.setShell('desktop')">桌面</button>
          <button :class="{ on: ui.shell === 'mobile' }" @click="ui.setShell('mobile')">
            <Smartphone :size="12" :stroke-width="1.75" />手机
          </button>
        </div>

        <button v-if="session.isDemo && !session.serverInfo.public_demo_only" class="btn btn-ink btn-sm" @click="unlockPrivate">
          <Unlock :size="14" />进入私人衣橱
        </button>
        <button
          v-else-if="!session.isDemo && session.serverInfo.owner_pin_configured"
          class="icon-btn"
          title="锁定私人衣橱"
          @click="session.lockOwner()"
        >
          <Lock :size="15" :stroke-width="1.6" />
        </button>
        <button v-if="!session.isDemo" class="btn btn-ink" @click="uploadOpen = true">
          <Plus :size="15" :stroke-width="1.75" />录入衣物
        </button>
      </div>
    </header>

    <main class="d-main">
      <div v-if="session.isDemo" class="demo-gate">
        <div class="gate-card card">
          <span class="eyebrow">FITFORGE · PUBLIC PROMO SANDBOX</span>
          <h1 class="serif">对外推广演示优先在手机端体验</h1>
          <p class="muted">
            当前处于公开演示模式（所有私人照片、体态与 API 密钥均被物理隔离）。你可以一键打开手机推广体验壳，或下载公开版 Muse 纯图 JSON 套件。
          </p>
          <div class="gate-acts">
            <button class="btn btn-ink btn-lg" @click="openPromoMobile">
              <Smartphone :size="16" />打开对外推广手机端（10 秒视觉验收）
            </button>
            <button class="btn btn-line btn-lg" @click="ui.museModalOpen = true">
              <Package :size="16" />下载 Muse 公开演示套件
            </button>
          </div>
        </div>
      </div>
      <KeepAlive v-else>
        <component :is="current" />
      </KeepAlive>
    </main>

    <ModalDialog :open="uploadOpen" title="录入衣物" :width="560" @close="uploadOpen = false">
      <UploadForm @done="uploadOpen = false" />
    </ModalDialog>

    <ModalDialog :open="ui.museModalOpen" title="Muse 纯图片 JSON 套件" :width="620" @close="ui.museModalOpen = false">
      <MuseBundleModal />
    </ModalDialog>
  </div>
</template>

<style scoped>
.d-app {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}
.topbar {
  position: sticky;
  top: 0;
  z-index: 50;
  height: var(--topbar-h);
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
  gap: 16px;
  padding: 0 20px;
  background: rgba(246, 244, 239, 0.8);
  backdrop-filter: saturate(1.4) blur(16px);
  -webkit-backdrop-filter: saturate(1.4) blur(16px);
  border-bottom: 1px solid var(--line);
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
  user-select: none;
}
.mono-mark {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  border-radius: 8px;
  background: linear-gradient(145deg, var(--cocoa), var(--ink));
  color: #e9dcc8;
  font-size: 17px;
  font-weight: 600;
  box-shadow: inset 0 0 0 1px rgba(155, 119, 72, 0.5);
}
.word {
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 0.3em;
}
.tabs {
  display: flex;
  gap: 24px;
  height: 100%;
}
.demo-banner {
  display: flex;
  align-items: center;
}
.tab {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 100%;
  font-size: 13.5px;
  color: var(--ink-3);
  transition: color 0.18s var(--ease);
}
.tab::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: -1px;
  height: 1.5px;
  background: var(--ink);
  transform: scaleX(0);
  transition: transform 0.28s var(--ease-spring);
}
.tab:hover {
  color: var(--ink);
}
.tab.on {
  color: var(--ink);
  font-weight: 500;
}
.tab.on::after {
  transform: scaleX(1);
}
.dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--ink-4);
}
.dot.ok {
  background: var(--ok);
}
.right {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
}
.lan {
  position: relative;
}
.lan-pop {
  position: absolute;
  right: 0;
  top: calc(100% + 8px);
  width: 300px;
  padding: 14px;
  border-radius: var(--r-md);
  background: var(--white);
  border: 1px solid var(--line);
  box-shadow: var(--shadow-float);
  z-index: 60;
}
.lp-sub {
  margin: 6px 0 10px;
  font-size: 11.5px;
  line-height: 1.5;
}
.lp-row {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 3px 3px 3px 10px;
  border-radius: var(--r-sm);
  background: var(--paper);
  margin-top: 4px;
}
.lp-row code {
  flex: 1;
  font-size: 12px;
}
.switch {
  display: flex;
  padding: 2px;
  border-radius: 999px;
  background: rgba(20, 19, 18, 0.06);
}
.switch button {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 26px;
  padding: 0 10px;
  border-radius: 999px;
  font-size: 11.5px;
  color: var(--ink-3);
}
.switch button.on {
  background: var(--white);
  color: var(--ink);
  box-shadow: 0 1px 3px rgba(20, 19, 18, 0.1);
}
.d-main {
  flex: 1;
  min-height: 0;
}
.demo-gate {
  min-height: calc(100vh - var(--topbar-h));
  display: grid;
  place-items: center;
  padding: 32px;
}
.gate-card {
  max-width: 620px;
  padding: 36px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  text-align: center;
  align-items: center;
}
.gate-card h1 {
  margin: 0;
  font-size: 36px;
  line-height: 1.15;
}
.gate-card p {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.65;
}
.gate-acts {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
  margin-top: 8px;
}
@media (max-width: 1240px) {
  .word {
    display: none;
  }
  .tabs {
    gap: 16px;
  }
}
</style>
