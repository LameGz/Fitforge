<script setup lang="ts">
import type { Evaluation } from '@/types'

defineProps<{ scores: Evaluation['scores'] | null | undefined; compact?: boolean }>()

const ROWS: { key: keyof Evaluation['scores']; label: string; en: string }[] = [
  { key: 'wearability', label: '可穿性', en: 'Wearability' },
  { key: 'cohesion', label: '完成度', en: 'Cohesion' },
  { key: 'physique_edge', label: '体格表现力', en: 'Physique' },
]
</script>

<template>
  <div class="bars" :class="{ compact }">
    <div v-for="r in ROWS" :key="r.key" class="bar-row">
      <div class="bar-head">
        <span class="lbl">{{ r.label }}<em v-if="!compact">{{ r.en }}</em></span>
        <span class="num val">{{ scores ? Math.round(scores[r.key]) : '—' }}</span>
      </div>
      <div class="track">
        <div class="fill" :style="{ transform: `scaleX(${scores ? Math.min(100, scores[r.key]) / 100 : 0})` }" />
      </div>
    </div>
  </div>
</template>

<style scoped>
.bars {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.bars.compact {
  gap: 9px;
}
.bar-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 5px;
}
.lbl {
  font-size: 12.5px;
  color: var(--ink-2);
}
.lbl em {
  margin-left: 6px;
  font-family: var(--serif);
  font-style: italic;
  font-size: 12px;
  color: var(--ink-4);
}
.val {
  font-size: 12px;
  color: var(--ink);
}
.track {
  height: 3px;
  border-radius: 3px;
  background: rgba(20, 19, 18, 0.07);
  overflow: hidden;
}
.fill {
  height: 100%;
  background: linear-gradient(90deg, var(--cocoa), var(--gold));
  transform-origin: left center;
  transition: transform 0.7s var(--ease-spring);
}
</style>
