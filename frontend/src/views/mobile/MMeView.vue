<script setup lang="ts">
import {
  Cpu,
  Lock,
  MessagesSquare,
  Package,
  ShoppingBag,
  Sparkles,
  Unlock,
  UserCheck,
} from 'lucide-vue-next'
import DailyPanel from '@/components/daily/DailyPanel.vue'
import { useSessionStore } from '@/stores/session'
import { useCriticStore } from '@/stores/critic'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'

const session = useSessionStore()
const critic = useCriticStore()
const studio = useStudioStore()
const ui = useUiStore()

async function enterPrivate() {
  const ok = await session.requestPrivateMode()
  if (ok && !studio.wardrobe.length) {
    await studio.bootstrap()
  }
}
</script>

<template>
  <div class="m-page">
    <header class="m-head">
      <div>
        <span class="eyebrow">{{ session.isDemo ? 'My Style Card' : 'Personal Atelier' }}</span>
        <h1 class="serif title">我的</h1>
      </div>
      <button
        v-if="!session.isDemo && session.serverInfo.owner_pin_configured"
        class="btn btn-line btn-sm"
        @click="session.lockOwner()"
      >
        <Lock :size="13" />锁定衣橱
      </button>
    </header>

    <!-- ── Demo Mode: Style Card + Public Muse Pack + Private Switch ── -->
    <template v-if="session.isDemo">
      <section v-if="critic.styleCard" class="card sc-box">
        <div class="row-top">
          <span class="eyebrow">PERSONAL STYLE CARD</span>
          <button class="btn btn-ghost btn-sm" @click="ui.mobileOverlay = 'onboarding'">重新测试</button>
        </div>
        <h2 class="serif sc-t">{{ critic.styleCard.style_title }}</h2>
        <p v-if="critic.styleCard.subtitle" class="muted sub">{{ critic.styleCard.subtitle }}</p>
        <div class="sw-row">
          <span v-for="(c, i) in critic.styleCard.palette" :key="i" class="sw-item">
            <i :style="{ background: c.hex }" />{{ c.name }}
          </span>
        </div>
        <ul class="f-list">
          <li v-for="(f, i) in critic.styleCard.formulas" :key="i">{{ f }}</li>
        </ul>
      </section>

      <section v-else class="card sc-box">
        <span class="eyebrow">30-SECOND ONBOARDING</span>
        <h3 class="h-section">还没有生成你的个人风格卡</h3>
        <p class="muted sub">3 步选出身材轮廓、五官对比与目标气质，立刻得到专属色板与避坑清单。</p>
        <button class="btn btn-ink btn-block" @click="ui.mobileOverlay = 'onboarding'">
          <Sparkles :size="14" />开始 30 秒风格测试
        </button>
      </section>

      <section class="grid-tools">
        <button class="tool card" @click="ui.mobileOverlay = 'muse'">
          <Package :size="18" :stroke-width="1.5" />
          <b>Muse 公开套件</b>
          <span class="muted">纯图 JSON 包</span>
        </button>
        <button
          v-if="!session.serverInfo.public_demo_only"
          class="tool card"
          @click="enterPrivate"
        >
          <Unlock :size="18" :stroke-width="1.5" />
          <b>进入私人衣橱</b>
          <span class="muted">{{ session.needsPin ? '需主人 PIN' : '本地私密模式' }}</span>
        </button>
      </section>
    </template>

    <!-- ── Private Mode: Quick Tools + Daily Calendar / Laundry / Formulas ── -->
    <template v-else>
      <section class="grid-tools">
        <button class="tool card" @click="ui.mobileOverlay = 'wishlist'">
          <ShoppingBag :size="18" :stroke-width="1.5" />
          <b>待购推演</b>
          <span class="muted">{{ studio.wishlist.length }} 件清单</span>
        </button>
        <button class="tool card" @click="ui.mobileOverlay = 'advisor'">
          <MessagesSquare :size="18" :stroke-width="1.5" />
          <b>国模 AI 顾问</b>
          <span class="muted">对话直推画布</span>
        </button>
        <button class="tool card" @click="ui.mobileOverlay = 'profile'">
          <UserCheck :size="18" :stroke-width="1.5" />
          <b>体态档案</b>
          <span class="muted">{{ studio.profile?.height_cm || 182 }}/{{ studio.profile?.weight_kg || 84 }}</span>
        </button>
        <button class="tool card" @click="ui.mobileOverlay = 'llm'">
          <Cpu :size="18" :stroke-width="1.5" />
          <b>国模 API</b>
          <span class="muted">9 大厂商接入</span>
        </button>
        <button class="tool card" @click="ui.mobileOverlay = 'muse'">
          <Package :size="18" :stroke-width="1.5" />
          <b>Muse 套件</b>
          <span class="muted">私人 / 公开 ZIP</span>
        </button>
        <button class="tool card" @click="ui.mobileOverlay = 'onboarding'">
          <Sparkles :size="18" :stroke-width="1.5" />
          <b>风格卡测试</b>
          <span class="muted">对外推广向导</span>
        </button>
      </section>

      <DailyPanel compact @loaded-formula="ui.mobileTab = 'today'" />
    </template>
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
.sc-box {
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.row-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.sc-t {
  margin: 0;
  font-size: 24px;
  line-height: 1.15;
}
.sub {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
}
.sw-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.sw-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
}
.sw-item i {
  width: 11px;
  height: 11px;
  border-radius: 50%;
  box-shadow: 0 0 0 1px rgba(20, 19, 18, 0.14);
}
.f-list {
  margin: 0;
  padding-left: 16px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--ink-2);
}
.grid-tools {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 10px;
}
.tool {
  padding: 13px 14px;
  text-align: left;
  display: flex;
  flex-direction: column;
  gap: 4px;
  color: var(--ink);
}
.tool b {
  font-size: 13.5px;
  margin-top: 2px;
}
.tool span {
  font-size: 11px;
}
</style>
