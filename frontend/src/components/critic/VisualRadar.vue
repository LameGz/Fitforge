<script setup lang="ts">
import { computed } from 'vue'
import type { CritiqueDim, DimKey } from '@/types/v2'
import { DIM_LABEL, DIM_ORDER } from '@/utils/critique'

const props = withDefaults(
  defineProps<{
    dims: Record<DimKey, CritiqueDim>
    afterDims?: Partial<Record<DimKey, CritiqueDim>> | null
    size?: number
  }>(),
  { size: 220, afterDims: null },
)

const CX = 110
const CY = 110
const R = 72
const LEVELS = [0.25, 0.5, 0.75, 1]

function pt(index: number, ratio: number): [number, number] {
  const angle = -Math.PI / 2 + (index * 2 * Math.PI) / 5
  return [CX + Math.cos(angle) * R * ratio, CY + Math.sin(angle) * R * ratio]
}

const rings = computed(() =>
  LEVELS.map((lv) => DIM_ORDER.map((_, i) => pt(i, lv).map((v) => v.toFixed(1)).join(',')).join(' ')),
)

const axes = computed(() =>
  DIM_ORDER.map((k, i) => {
    const [x, y] = pt(i, 1)
    const [lx, ly] = pt(i, 1.28)
    return {
      key: k,
      label: props.dims[k]?.label || DIM_LABEL[k],
      score: props.dims[k]?.score ?? 0,
      x,
      y,
      lx,
      ly,
    }
  }),
)

const polygon = computed(() =>
  DIM_ORDER.map((k, i) => {
    const score = Math.min(100, Math.max(0, props.dims[k]?.score ?? 0)) / 100
    return pt(i, score).map((v) => v.toFixed(1)).join(',')
  }).join(' '),
)

const afterPolygon = computed(() => {
  if (!props.afterDims || !Object.keys(props.afterDims).length) return ''
  return DIM_ORDER.map((k, i) => {
    const score = Math.min(100, Math.max(0, props.afterDims?.[k]?.score ?? props.dims[k]?.score ?? 0)) / 100
    return pt(i, score).map((v) => v.toFixed(1)).join(',')
  }).join(' ')
})
</script>

<template>
  <svg
    class="radar"
    :width="size"
    :height="size"
    viewBox="0 0 220 220"
    role="img"
    aria-label="五维视觉审美雷达图"
  >
    <polygon
      v-for="(pts, idx) in rings"
      :key="idx"
      :points="pts"
      fill="none"
      stroke="rgba(20,19,18,0.09)"
      stroke-width="1"
    />
    <line
      v-for="a in axes"
      :key="a.key"
      :x1="CX"
      :y1="CY"
      :x2="a.x"
      :y2="a.y"
      stroke="rgba(20,19,18,0.09)"
      stroke-width="1"
    />
    <polygon
      v-if="afterPolygon"
      :points="afterPolygon"
      fill="rgba(77, 107, 79, 0.14)"
      stroke="#4D6B4F"
      stroke-width="1.5"
      stroke-dasharray="4 3"
    />
    <polygon
      :points="polygon"
      fill="rgba(92, 61, 46, 0.2)"
      stroke="#5C3D2E"
      stroke-width="2"
      stroke-linejoin="round"
    />
    <g v-for="a in axes" :key="`${a.key}-lbl`" class="lbl">
      <text :x="a.lx" :y="a.ly - 3" text-anchor="middle" class="t-name">{{ a.label }}</text>
      <text :x="a.lx" :y="a.ly + 10" text-anchor="middle" class="t-score">{{ a.score }}</text>
    </g>
  </svg>
</template>

<style scoped>
.radar {
  display: block;
  margin: 0 auto;
  overflow: visible;
}
.t-name {
  font-size: 9.5px;
  fill: var(--ink-3);
  font-family: var(--sans);
}
.t-score {
  font-size: 10px;
  font-weight: 600;
  fill: var(--ink);
  font-family: var(--mono);
}
</style>
