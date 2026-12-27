<script setup lang="ts">
import { computed, ref } from 'vue'
import { Crown, RotateCw, MoveDiagonal2, Shirt } from 'lucide-vue-next'
import { useStudioStore } from '@/stores/studio'
import { cutoutOf } from '@/utils/catalog'
import { PIECE_BASE } from '@/utils/poster'

const props = withDefaults(defineProps<{ touch?: boolean; masthead?: boolean }>(), { masthead: true })
const emit = defineEmits<{ requestPick: [] }>()

const studio = useStudioStore()
const root = ref<HTMLElement | null>(null)
const live = ref(false)

const sorted = computed(() => [...studio.placedItems].sort((a, b) => a.p.z - b.p.z))
const today = computed(() => {
  const d = new Date()
  return `${d.getFullYear()}.${String(d.getMonth() + 1).padStart(2, '0')}.${String(d.getDate()).padStart(2, '0')}`
})

/* ───────────── Pointer-Events gesture engine ─────────────
 * 1 finger / mouse on piece   → drag
 * 2 fingers anywhere          → pinch-scale + twist-rotate selected piece
 * corner handle               → scale    · top handle → rotate
 * wheel                       → scale    · shift/alt + wheel → rotate
 */
type Mode = 'idle' | 'drag' | 'pinch' | 'scale' | 'rotate'
const pointers = new Map<number, { x: number; y: number }>()
let mode: Mode = 'idle'
let rect: DOMRect | null = null
let moved = false
let downOnEmpty = false
let lastTap = { id: '', t: 0 }
const g = { x: 0, y: 0, px: 0, py: 0, scale: 1, rot: 0, dist: 1, angle: 0, cx: 0, cy: 0 }

const dist = (a: { x: number; y: number }, b: { x: number; y: number }) => Math.hypot(b.x - a.x, b.y - a.y) || 1
const angle = (a: { x: number; y: number }, b: { x: number; y: number }) =>
  (Math.atan2(b.y - a.y, b.x - a.x) * 180) / Math.PI

function baseline(handle: string | null) {
  const p = studio.selected
  if (!p || !rect) {
    mode = 'idle'
    return
  }
  const pts = [...pointers.values()]
  g.px = p.x
  g.py = p.y
  g.scale = p.scale
  g.rot = p.rotation
  g.cx = rect.left + p.x * rect.width
  g.cy = rect.top + p.y * rect.height
  if (pts.length >= 2) {
    mode = 'pinch'
    g.dist = dist(pts[0], pts[1])
    g.angle = angle(pts[0], pts[1])
  } else if (handle === 'scale' || handle === 'rotate') {
    mode = handle
    const c = { x: g.cx, y: g.cy }
    g.dist = dist(c, pts[0])
    g.angle = angle(c, pts[0])
  } else {
    mode = 'drag'
    g.x = pts[0].x
    g.y = pts[0].y
  }
}

function onDown(e: PointerEvent) {
  if (e.pointerType === 'mouse' && e.button !== 0) return
  const target = e.target as HTMLElement
  const pieceEl = target.closest<HTMLElement>('[data-piece]')
  const handleEl = target.closest<HTMLElement>('[data-handle]')
  rect = root.value?.getBoundingClientRect() ?? null
  pointers.set(e.pointerId, { x: e.clientX, y: e.clientY })
  root.value?.setPointerCapture(e.pointerId)
  moved = false

  if (pointers.size === 1) {
    downOnEmpty = !pieceEl
    if (pieceEl) {
      const id = pieceEl.dataset.piece ?? ''
      const now = performance.now()
      if (lastTap.id === id && now - lastTap.t < 320 && !handleEl) studio.bringToFront(id)
      lastTap = { id, t: now }
      studio.selectedId = id
    } else studio.selectedId = null
  }
  if (pieceEl || pointers.size >= 2) {
    live.value = true
    baseline(handleEl?.dataset.handle ?? null)
  } else {
    mode = 'idle'
  }
}

function onMove(e: PointerEvent) {
  if (!pointers.has(e.pointerId)) return
  pointers.set(e.pointerId, { x: e.clientX, y: e.clientY })
  if (mode === 'idle' || !rect || !studio.selectedId) return
  const id = studio.selectedId
  const pts = [...pointers.values()]
  moved = true
  if (mode === 'drag') {
    studio.updatePlacement(id, {
      x: g.px + (pts[0].x - g.x) / rect.width,
      y: g.py + (pts[0].y - g.y) / rect.height,
    })
  } else if (mode === 'pinch' && pts.length >= 2) {
    studio.updatePlacement(id, {
      scale: g.scale * (dist(pts[0], pts[1]) / g.dist),
      rotation: g.rot + (angle(pts[0], pts[1]) - g.angle),
    })
  } else if (mode === 'scale') {
    studio.updatePlacement(id, { scale: g.scale * (dist({ x: g.cx, y: g.cy }, pts[0]) / g.dist) })
  } else if (mode === 'rotate') {
    studio.updatePlacement(id, { rotation: g.rot + (angle({ x: g.cx, y: g.cy }, pts[0]) - g.angle) })
  }
}

function onUp(e: PointerEvent) {
  if (!pointers.has(e.pointerId)) return
  pointers.delete(e.pointerId)
  if (pointers.size === 1 && mode === 'pinch') {
    baseline(null) // continue as drag with the remaining finger
    return
  }
  if (pointers.size === 0) {
    if (downOnEmpty && !moved && !studio.placed.length) emit('requestPick')
    mode = 'idle'
    live.value = false
  }
}

function onWheel(e: WheelEvent) {
  const p = studio.selected
  if (!p) return
  e.preventDefault()
  if (e.shiftKey || e.altKey) studio.updatePlacement(p.item_id, { rotation: p.rotation + (e.deltaY > 0 ? 3 : -3) })
  else studio.updatePlacement(p.item_id, { scale: p.scale * (e.deltaY < 0 ? 1.06 : 0.94) })
}

function onKey(e: KeyboardEvent) {
  const p = studio.selected
  if (!p) return
  const step = e.shiftKey ? 0.03 : 0.008
  const map: Record<string, () => void> = {
    ArrowLeft: () => studio.updatePlacement(p.item_id, { x: p.x - step }),
    ArrowRight: () => studio.updatePlacement(p.item_id, { x: p.x + step }),
    ArrowUp: () => studio.updatePlacement(p.item_id, { y: p.y - step }),
    ArrowDown: () => studio.updatePlacement(p.item_id, { y: p.y + step }),
    Delete: () => studio.removeFromCanvas(p.item_id),
    Backspace: () => studio.removeFromCanvas(p.item_id),
    '[': () => studio.updatePlacement(p.item_id, { rotation: p.rotation - 3 }),
    ']': () => studio.updatePlacement(p.item_id, { rotation: p.rotation + 3 }),
    '=': () => studio.nudgeSelected({ scale: 1.06 }),
    '+': () => studio.nudgeSelected({ scale: 1.06 }),
    '-': () => studio.nudgeSelected({ scale: 0.94 }),
    Escape: () => (studio.selectedId = null),
  }
  const fn = map[e.key]
  if (fn) {
    e.preventDefault()
    fn()
  }
}

defineExpose({ el: root })
</script>

<template>
  <div
    ref="root"
    class="canvas"
    :class="{ touch: props.touch, live }"
    tabindex="0"
    aria-label="3:4 搭配画布"
    @pointerdown="onDown"
    @pointermove="onMove"
    @pointerup="onUp"
    @pointercancel="onUp"
    @lostpointercapture="onUp"
    @wheel="onWheel"
    @keydown="onKey"
  >
    <div v-if="masthead" class="masthead" aria-hidden="true">
      <span class="brand">FITFORGE</span>
      <span class="num date">{{ today }}</span>
    </div>

    <div
      v-for="{ p, item } in sorted"
      :key="p.item_id"
      class="piece"
      :class="{ selected: studio.selectedId === p.item_id, wish: item.is_wishlist }"
      :data-piece="p.item_id"
      :style="{
        left: `${p.x * 100}%`,
        top: `${p.y * 100}%`,
        width: `${PIECE_BASE * p.scale * 100}%`,
        zIndex: p.z,
        transform: `translate(-50%, -50%) rotate(${p.rotation}deg)`,
      }"
    >
      <img class="garment" :src="cutoutOf(item)" :alt="item.name" draggable="false" />
      <span v-if="studio.anchorId === p.item_id" class="anchor-tag"><Crown :size="10" :stroke-width="1.75" />主角</span>
      <span v-if="item.is_wishlist" class="virtual-tag">VIRTUAL</span>
      <template v-if="studio.selectedId === p.item_id">
        <span class="handle rot" data-handle="rotate" title="拖动旋转"><RotateCw :size="11" :stroke-width="1.75" /></span>
        <span class="handle scl" data-handle="scale" title="拖动缩放"><MoveDiagonal2 :size="11" :stroke-width="1.75" /></span>
      </template>
    </div>

    <div v-if="!studio.placed.length" class="empty-state">
      <Shirt :size="30" :stroke-width="1" />
      <p class="serif t">Compose your look</p>
      <p class="s">{{ props.touch ? '点「选衣」挑单品，或横滑选一套定制方案' : '从左侧选衣器点选单品，或生成 4 套定制方案' }}</p>
    </div>

    <div v-if="masthead && studio.lookTitle && studio.placed.length" class="caption" aria-hidden="true">
      <span class="serif">{{ studio.lookTitle }}</span>
    </div>
  </div>
</template>

<style scoped>
.canvas {
  position: relative;
  width: 100%;
  aspect-ratio: 3 / 4;
  border-radius: 4px;
  overflow: hidden;
  background:
    url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' stitchTiles='stitch'/%3E%3CfeColorMatrix values='0 0 0 0 0.35 0 0 0 0 0.3 0 0 0 0 0.25 0 0 0 .05 0'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E"),
    radial-gradient(110% 80% at 50% 40%, #fbfaf6 0%, #f4f1ea 58%, #ece8df 100%);
  box-shadow: 0 1px 0 rgba(255, 255, 255, 0.8) inset, 0 0 0 1px var(--line), 0 24px 60px -36px rgba(40, 30, 20, 0.35);
  touch-action: none;
  user-select: none;
  outline: none;
  contain: layout paint;
}
.canvas:focus-visible {
  box-shadow: 0 0 0 1px var(--gold), 0 24px 60px -36px rgba(40, 30, 20, 0.35);
}
.masthead {
  position: absolute;
  top: 3.2%;
  left: 5%;
  right: 5%;
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  pointer-events: none;
  z-index: 0;
}
.brand {
  font-size: clamp(8px, 1.4cqw, 11px);
  font-weight: 600;
  letter-spacing: 0.32em;
  color: rgba(20, 19, 18, 0.62);
}
.date {
  font-size: clamp(8px, 1.3cqw, 10.5px);
  color: rgba(20, 19, 18, 0.42);
}
.canvas {
  container-type: inline-size;
}
.caption {
  position: absolute;
  left: 5%;
  bottom: 3.4%;
  right: 30%;
  pointer-events: none;
  z-index: 0;
  font-size: clamp(13px, 3.4cqw, 22px);
  color: rgba(20, 19, 18, 0.78);
  font-style: italic;
  line-height: 1.15;
}
.piece {
  position: absolute;
  cursor: grab;
  transform-origin: center center;
  will-change: left, top, transform;
}
.live .piece.selected {
  cursor: grabbing;
}
.piece img {
  width: 100%;
  height: auto;
}
.piece.selected::before {
  content: '';
  position: absolute;
  inset: -6px;
  border: 1px dashed rgba(20, 19, 18, 0.42);
  border-radius: 6px;
  pointer-events: none;
}
.handle {
  position: absolute;
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--white);
  color: var(--ink);
  box-shadow: 0 0 0 1px var(--line-2), 0 4px 10px -4px rgba(20, 19, 18, 0.35);
  touch-action: none;
}
.handle.rot {
  top: -34px;
  left: 50%;
  transform: translateX(-50%);
  cursor: grab;
}
.handle.rot::after {
  content: '';
  position: absolute;
  top: 22px;
  left: 50%;
  width: 1px;
  height: 7px;
  background: rgba(20, 19, 18, 0.35);
}
.handle.scl {
  right: -17px;
  bottom: -17px;
  cursor: nwse-resize;
}
.touch .handle {
  width: 28px;
  height: 28px;
}
.touch .handle.rot {
  top: -42px;
}
.touch .handle.rot::after {
  top: 28px;
  height: 8px;
}
.anchor-tag,
.virtual-tag {
  position: absolute;
  left: 50%;
  transform: translateX(-50%);
  white-space: nowrap;
  pointer-events: none;
}
.anchor-tag {
  top: -4px;
  display: inline-flex;
  align-items: center;
  gap: 3px;
  height: 18px;
  padding: 0 7px;
  border-radius: 999px;
  background: var(--cocoa);
  color: #f3e9dc;
  font-size: 10px;
  letter-spacing: 0.06em;
}
.virtual-tag {
  bottom: -2px;
  font-family: var(--mono);
  font-size: 8.5px;
  letter-spacing: 0.18em;
  color: var(--gold);
  background: rgba(255, 255, 255, 0.8);
  padding: 1px 6px;
  border-radius: 3px;
}
.empty-state {
  position: absolute;
  inset: 0;
  display: grid;
  place-content: center;
  justify-items: center;
  gap: 6px;
  text-align: center;
  color: var(--ink-4);
  pointer-events: none;
  padding: 0 14%;
}
.empty-state .t {
  margin: 6px 0 0;
  font-size: 24px;
  font-style: italic;
  color: var(--ink-2);
}
.empty-state .s {
  margin: 0;
  font-size: 12.5px;
  color: var(--ink-3);
}
</style>
