<script setup lang="ts">
import { Sparkles, Loader2, Crown, X } from 'lucide-vue-next'
import ToggleSwitch from '@/components/common/ToggleSwitch.vue'
import { useStudioStore } from '@/stores/studio'
import { OCCASIONS, STYLES } from '@/utils/catalog'

defineProps<{ compact?: boolean }>()
const studio = useStudioStore()
</script>

<template>
  <div class="controls" :class="{ compact }">
    <div class="block">
      <span class="field-label">场景</span>
      <div class="chip-row">
        <button
          v-for="o in OCCASIONS"
          :key="o.value"
          class="chip"
          :class="{ on: studio.occasion === o.value }"
          @click="studio.occasion = o.value"
        >
          {{ o.label }}
        </button>
      </div>
    </div>
    <div class="block">
      <span class="field-label">路线气质</span>
      <div class="chip-row">
        <button
          v-for="s in STYLES"
          :key="s.value"
          class="chip gold"
          :class="{ on: studio.targetStyle === s.value }"
          @click="studio.targetStyle = s.value"
        >
          {{ s.label }}
        </button>
      </div>
    </div>
    <div class="toggles">
      <ToggleSwitch v-model="studio.needBag" label="需要背包" />
      <ToggleSwitch v-model="studio.includeWishlist" label="含待购推演" />
    </div>
    <div v-if="studio.anchorId" class="anchor">
      <Crown :size="13" :stroke-width="1.5" />
      <span class="nm">主角 · {{ studio.itemById(studio.anchorId)?.name }}</span>
      <button class="icon-btn x" aria-label="取消主角" @click="studio.anchorId = null"><X :size="13" :stroke-width="1.5" /></button>
    </div>
    <button class="btn btn-ink btn-lg btn-block" :disabled="studio.recommending" @click="studio.recommend()">
      <Loader2 v-if="studio.recommending" :size="16" :stroke-width="1.5" class="spin" />
      <Sparkles v-else :size="16" :stroke-width="1.5" />
      生成 4 套定制方案
    </button>
  </div>
</template>

<style scoped>
.controls {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.block {
  display: flex;
  flex-direction: column;
  gap: 7px;
}
.toggles {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 6px 12px;
  border-radius: var(--r-md);
  background: var(--white);
  border: 1px solid var(--line);
}
.anchor {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 6px 6px 6px 12px;
  border-radius: 999px;
  background: var(--gold-soft);
  color: var(--cocoa);
  font-size: 12px;
}
.anchor .nm {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.anchor .x {
  width: 24px;
  height: 24px;
  color: var(--cocoa);
}
</style>
