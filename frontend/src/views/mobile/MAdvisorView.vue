<script setup lang="ts">
import { computed } from 'vue'
import { Settings2, UserRound } from 'lucide-vue-next'
import StylistChat from '@/components/studio/StylistChat.vue'
import { useLlmStore } from '@/stores/llm'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()
const llm = useLlmStore()
const studio = useStudioStore()

const modelLabel = computed(() => {
  const c = llm.config.chat
  if (!c.has_api_key) return '未接入国模'
  return c.model || llm.providerById(c.provider ?? '')?.name || '已接入'
})
const profileLabel = computed(() => {
  const p = studio.profile
  return p?.height_cm && p?.weight_kg ? `${p.height_cm}/${p.weight_kg}` : '体态'
})
</script>

<template>
  <div class="m-adv">
    <header class="a-head">
      <div class="a-title">
        <span class="serif t">AI 顾问</span>
        <span class="model num" :class="{ ok: llm.config.chat.has_api_key }"><i />{{ modelLabel }}</span>
      </div>
      <div class="a-acts">
        <button class="pill-btn" @click="ui.mobileOverlay = 'profile'">
          <UserRound :size="15" :stroke-width="1.5" /><span class="num">{{ profileLabel }}</span>
        </button>
        <button class="icon-btn" aria-label="国模接口配置" @click="ui.mobileOverlay = 'llm'">
          <Settings2 :size="18" :stroke-width="1.5" />
        </button>
      </div>
    </header>
    <div class="a-body">
      <StylistChat fullscreen @loaded="ui.mobileOverlay = null; ui.mobileTab = 'today'" @configure="ui.mobileOverlay = 'llm'" />
    </div>
  </div>
</template>

<style scoped>
.m-adv {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
}
.a-head {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: calc(10px + var(--safe-t)) 14px 10px 16px;
  border-bottom: 1px solid var(--line);
  background: rgba(246, 244, 239, 0.92);
}
.a-title {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.t {
  font-size: 22px;
  line-height: 1;
}
.model {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 10.5px;
  color: var(--ink-3);
}
.model i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--ink-4);
}
.model.ok i {
  background: var(--ok);
}
.a-acts {
  display: flex;
  align-items: center;
  gap: 4px;
}
.pill-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 32px;
  padding: 0 11px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--white);
  font-size: 12px;
}
.a-body {
  flex: 1;
  min-height: 0;
  padding: 12px 14px 10px;
}
</style>
