<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Check, Copy, Download, Loader2, Package, RefreshCw, ShieldCheck } from 'lucide-vue-next'
import { useDailyStore } from '@/stores/daily'
import { useSessionStore } from '@/stores/session'
import { useUiStore } from '@/stores/ui'
import { copyText } from '@/utils/catalog'

const daily = useDailyStore()
const session = useSessionStore()
const ui = useUiStore()
const copied = ref(false)

onMounted(() => {
  daily.loadMuseStatus()
})

const MUSE_PROMPT = `你是 Fitforge 视觉审美顾问。请先完整读取附件中的 muse_master_bundle.json（或 muse_inline_compact.json）及配套图片目录（纯静态图，不含视频）。
执行规则：
1. 先核对 profile 体态与 wardrobe 现役衣橱 + wishlist 待购清单；
2. 严守 5 套视觉解剖语法（叠穿露边 cm、60/30/10 色彩与靠脸反差、四锚点廓形、材质四轴反差、C1–C5 毒舌验收）；
3. 每次点评我的今日穿搭，必须先给 1 句毒舌判断 + C1–C5 定位 + 只改 1 件的 Before→After 方案。`

function fmtBytes(bytes: number | null) {
  if (!bytes) return '—'
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(2)} MB`
}

async function copyBootPrompt() {
  if (await copyText(MUSE_PROMPT)) {
    copied.value = true
    ui.toast('Muse 启动提示词已复制', 'success')
    setTimeout(() => (copied.value = false), 1600)
  }
}
</script>

<template>
  <div class="muse">
    <p class="muted intro">
      一键导出喂给 <b>Muse / 多模态 Agent</b> 的纯图片 JSON 套件（零视频、全去重高清静帧 + 视觉解剖卡 + 结构化清单）。
    </p>

    <div class="cards">
      <!-- Public Git-Safe Demo Pack -->
      <div class="pack">
        <div class="p-head">
          <span class="badge ok">PUBLIC · Git 可公开</span>
          <span class="num muted">{{ fmtBytes(daily.museStatus?.public_manifest.size_bytes ?? null) }}</span>
        </div>
        <h4>Muse 公开演示套件</h4>
        <p class="muted desc">
          仅含 16 张原创重绘视觉解剖图版 + 16 张原创衣物插画 + 3 体型示范衣橱，零个人照片、零版权风险。
        </p>
        <div class="meta num">
          <span>图版 {{ daily.museStatus?.public_manifest.cards ?? '—' }} 张</span>
          <span>图片 {{ daily.museStatus?.public_manifest.images ?? '—' }} 张</span>
        </div>
        <a
          class="btn btn-ink btn-sm"
          :href="daily.museStatus?.download_urls.public || '/api/muse/download/public'"
          download
        >
          <Download :size="13" />下载 fitforge-muse-public.zip
        </a>
      </div>

      <!-- Private Real-Photo Pack (Hidden in public demo mode!) -->
      <div v-if="!session.isDemo" class="pack priv">
        <div class="p-head">
          <span class="badge gold"><ShieldCheck :size="11" /> PRIVATE · 仅限本地</span>
          <span class="num muted">{{ fmtBytes(daily.museStatus?.private_manifest.size_bytes ?? null) }}</span>
        </div>
        <h4>Muse 私人实图全量套件</h4>
        <p class="muted desc">
          含你的全部 24 件真实衣橱抠图 + 15 件待购清单 + 去重实穿案例静帧 + 完整体态档案（绝不推送至公开 Git）。
        </p>
        <div class="meta num">
          <span>图版 {{ daily.museStatus?.private_manifest.cards ?? '—' }} 张</span>
          <span>图片 {{ daily.museStatus?.private_manifest.images ?? '—' }} 张</span>
        </div>
        <a
          class="btn btn-gold btn-sm"
          :href="daily.museStatus?.download_urls.private || '/api/muse/download/private'"
          download
        >
          <Package :size="13" />下载 fitforge-muse-private.zip
        </a>
      </div>
    </div>

    <div v-if="!session.isDemo" class="rebuild-row">
      <button class="btn btn-line btn-sm" :disabled="daily.museRebuilding" @click="daily.rebuildMuse()">
        <Loader2 v-if="daily.museRebuilding" :size="13" class="spin" />
        <RefreshCw v-else :size="13" />
        重新打包刷新两套 ZIP
      </button>
    </div>

    <div class="prompt-box">
      <div class="p-head">
        <span class="eyebrow">喂给 MUSE 的开场提示词</span>
        <button class="btn btn-ghost btn-sm" @click="copyBootPrompt">
          <Check v-if="copied" :size="13" /><Copy v-else :size="13" />{{ copied ? '已复制' : '复制' }}
        </button>
      </div>
      <pre>{{ MUSE_PROMPT }}</pre>
    </div>
  </div>
</template>

<style scoped>
.muse {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.intro {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.55;
}
.cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 12px;
}
.pack {
  padding: 14px;
  border-radius: var(--r-md);
  background: var(--paper);
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.pack.priv {
  border-color: rgba(155, 119, 72, 0.35);
  background: #fbf8f1;
}
.pack h4 {
  margin: 0;
  font-size: 14px;
}
.p-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.desc {
  margin: 0;
  font-size: 11.5px;
  line-height: 1.5;
}
.meta {
  display: flex;
  gap: 12px;
  font-size: 11px;
  color: var(--ink-2);
}
.pack a {
  text-decoration: none;
  align-self: flex-start;
  margin-top: 2px;
}
.rebuild-row {
  display: flex;
  justify-content: flex-start;
}
.prompt-box {
  padding: 12px;
  border-radius: var(--r-md);
  background: var(--white);
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.prompt-box pre {
  margin: 0;
  white-space: pre-wrap;
  font-family: var(--sans);
  font-size: 11.5px;
  line-height: 1.55;
  color: var(--ink-2);
}
</style>
