<script setup lang="ts">
import { ref, watch, onBeforeUnmount } from 'vue'
import { X } from 'lucide-vue-next'

const props = withDefaults(
  defineProps<{ open: boolean; title?: string; subtitle?: string; height?: 'half' | 'tall' | 'auto' }>(),
  { height: 'half' },
)
const emit = defineEmits<{ close: [] }>()

const dragY = ref(0)
let startY = 0
let dragging = false

function onDown(e: PointerEvent) {
  dragging = true
  startY = e.clientY
  ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
}
function onMove(e: PointerEvent) {
  if (!dragging) return
  dragY.value = Math.max(0, e.clientY - startY)
}
function onUp() {
  if (!dragging) return
  dragging = false
  if (dragY.value > 90) emit('close')
  dragY.value = 0
}

function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape' && props.open) emit('close')
}
watch(
  () => props.open,
  (o) => {
    if (o) window.addEventListener('keydown', onKey)
    else window.removeEventListener('keydown', onKey)
  },
)
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <Teleport defer to="#sheet-root">
    <Transition name="fade">
      <div v-if="open" class="scrim" @click="emit('close')" />
    </Transition>
    <Transition name="slide-up">
      <section
        v-if="open"
        class="sheet"
        :class="height"
        role="dialog"
        aria-modal="true"
        :style="dragY ? { transform: `translateY(${dragY}px)`, transition: 'none' } : undefined"
      >
        <header
          class="sheet-head"
          @pointerdown="onDown"
          @pointermove="onMove"
          @pointerup="onUp"
          @pointercancel="onUp"
        >
          <span class="grabber" />
          <div v-if="title" class="sheet-title">
            <div>
              <h3 class="h-section">{{ title }}</h3>
              <p v-if="subtitle" class="muted sub">{{ subtitle }}</p>
            </div>
            <button class="icon-btn" aria-label="关闭" @pointerdown.stop @click="emit('close')">
              <X :size="18" :stroke-width="1.5" />
            </button>
          </div>
        </header>
        <div class="sheet-body">
          <slot />
        </div>
        <footer v-if="$slots.footer" class="sheet-foot">
          <slot name="footer" />
        </footer>
      </section>
    </Transition>
  </Teleport>
</template>

<style scoped>
.scrim {
  position: absolute;
  inset: 0;
  pointer-events: auto;
  z-index: 80;
  background: rgba(20, 19, 18, 0.32);
  backdrop-filter: blur(2px);
}
.sheet {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 81;
  pointer-events: auto;
  display: flex;
  flex-direction: column;
  max-height: 92%;
  background: var(--paper);
  border-radius: 22px 22px 0 0;
  box-shadow: var(--shadow-sheet);
  padding-bottom: var(--safe-b);
}
.sheet.half {
  height: 62%;
}
.sheet.tall {
  height: 88%;
}
.sheet.auto {
  height: auto;
}
.sheet-head {
  flex: none;
  padding: 8px 18px 6px;
  touch-action: none;
  cursor: grab;
}
.grabber {
  display: block;
  width: 38px;
  height: 4px;
  margin: 0 auto 10px;
  border-radius: 4px;
  background: rgba(20, 19, 18, 0.16);
}
.sheet-title {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}
.sub {
  margin: 2px 0 0;
  font-size: 12px;
}
.sheet-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 6px 18px 18px;
  overscroll-behavior: contain;
}
.sheet-foot {
  flex: none;
  padding: 10px 18px 14px;
  border-top: 1px solid var(--line);
  background: rgba(246, 244, 239, 0.94);
}
</style>
