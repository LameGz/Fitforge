<script setup lang="ts">
import type { Swatch } from '@/types'

withDefaults(defineProps<{ colors: Swatch[] | null | undefined; height?: number; labels?: boolean }>(), {
  height: 6,
  labels: true,
})
</script>

<template>
  <div class="strip-wrap">
    <div class="strip" :style="{ height: `${height}px` }">
      <template v-if="colors && colors.length">
        <span
          v-for="(c, i) in colors"
          :key="i"
          :style="{ flexGrow: Math.max(0.02, c.ratio ?? 0.1), background: c.hex }"
          :title="`${c.name} ${Math.round((c.ratio ?? 0) * 100)}%`"
        />
      </template>
      <span v-else class="placeholder" />
    </div>
    <div v-if="labels && colors && colors.length" class="legend">
      <span v-for="(c, i) in colors.slice(0, 5)" :key="i" class="lg-item">
        <i :style="{ background: c.hex }" />{{ c.name }}
        <b class="num">{{ Math.round((c.ratio ?? 0) * 100) }}%</b>
      </span>
    </div>
  </div>
</template>

<style scoped>
.strip {
  display: flex;
  width: 100%;
  border-radius: 999px;
  overflow: hidden;
  gap: 1.5px;
  background: var(--paper);
}
.strip span {
  flex-basis: 0;
  transition: flex-grow 0.6s var(--ease-spring);
}
.placeholder {
  flex-grow: 1;
  background: rgba(20, 19, 18, 0.06);
}
.legend {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 12px;
  margin-top: 8px;
}
.lg-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  color: var(--ink-3);
}
.lg-item i {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  box-shadow: 0 0 0 1px rgba(20, 19, 18, 0.12);
}
.lg-item b {
  font-weight: 500;
  font-size: 10px;
  color: var(--ink-4);
}
</style>
