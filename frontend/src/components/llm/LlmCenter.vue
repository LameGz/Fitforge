<script setup lang="ts">
import { onMounted } from 'vue'
import { RefreshCw } from 'lucide-vue-next'
import SlotCard from './SlotCard.vue'
import OpenApiPanel from './OpenApiPanel.vue'
import { useLlmStore } from '@/stores/llm'

defineProps<{ mobile?: boolean }>()
const llm = useLlmStore()
onMounted(() => llm.load())
</script>

<template>
  <div class="center" :class="{ mobile }">
    <header v-if="!mobile" class="c-head">
      <div>
        <span class="eyebrow">Domestic Model Hub</span>
        <h1 class="h-display">国模 API 接入中心</h1>
        <p class="muted lead">点一下品牌自动填好官方地址与推荐模型，只需粘贴 Key → 测试连通 → 保存。</p>
      </div>
      <button class="btn btn-ghost btn-sm" @click="llm.load(true)"><RefreshCw :size="13" :stroke-width="1.5" />刷新状态</button>
    </header>
    <p v-if="llm.loaded && !llm.remote" class="offline">后端暂未提供 /api/llm/providers，已使用内置国模预设；保存需要后端在线。</p>

    <div class="slots">
      <SlotCard kind="chat" index="1" title="穿搭对话国模" en="Chat LLM" desc="驱动 AI 顾问对话与整套搭配推荐。推荐 DeepSeek / Kimi / Qwen-Max / 豆包。" />
      <SlotCard kind="vision" index="2" title="衣物拍照识图国模" en="Vision VLM" desc="拍照入库后自动识别品类、版型、材质与场合。推荐 Qwen-VL-Max / GLM-4.5V / 豆包 Vision。" />
      <SlotCard kind="tryon" index="3" title="换装生图接口" en="Try-On" desc="可选：把画布搭配生成上身效果图。支持豆包 Seedream / 可灵等。" optional />
    </div>

    <OpenApiPanel />
  </div>
</template>

<style scoped>
.center {
  display: flex;
  flex-direction: column;
  gap: 20px;
}
.c-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 20px;
}
.c-head .h-display {
  margin-top: 6px;
}
.lead {
  margin: 8px 0 0;
  font-size: 13px;
}
.offline {
  margin: 0;
  padding: 9px 12px;
  border-radius: var(--r-sm);
  background: var(--gold-soft);
  color: var(--cocoa);
  font-size: 12px;
}
.slots {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
  align-items: stretch;
}
@media (max-width: 1180px) {
  .slots {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
.mobile .slots,
.mobile :deep(.grid) {
  grid-template-columns: 1fr;
}
</style>
