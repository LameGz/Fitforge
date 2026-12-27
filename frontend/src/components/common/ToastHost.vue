<script setup lang="ts">
import { Check, AlertCircle } from 'lucide-vue-next'
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()
</script>

<template>
  <div class="toast-host" aria-live="polite">
    <TransitionGroup name="toast">
      <div v-for="t in ui.toasts" :key="t.id" class="toast" :class="t.tone">
        <Check v-if="t.tone === 'success'" :size="14" :stroke-width="1.75" />
        <AlertCircle v-else-if="t.tone === 'error'" :size="14" :stroke-width="1.75" />
        <span>{{ t.text }}</span>
      </div>
    </TransitionGroup>
  </div>
</template>

<style scoped>
.toast-host {
  position: fixed;
  left: 50%;
  bottom: calc(24px + var(--safe-b));
  transform: translateX(-50%);
  z-index: 1000;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  pointer-events: none;
}
:global(html[data-shell='mobile']) .toast-host {
  bottom: auto;
  top: calc(14px + var(--safe-t));
}
.toast {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  max-width: min(88vw, 460px);
  padding: 9px 16px;
  border-radius: 999px;
  background: rgba(20, 19, 18, 0.92);
  color: var(--paper);
  font-size: 12.5px;
  letter-spacing: 0.01em;
  box-shadow: 0 10px 30px -10px rgba(20, 19, 18, 0.5);
  backdrop-filter: blur(10px);
}
.toast.success svg {
  color: #b9d3b5;
}
.toast.error {
  background: rgba(92, 42, 30, 0.95);
}
.toast-enter-active,
.toast-leave-active {
  transition: all 0.28s var(--ease);
}
.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translateY(8px) scale(0.98);
}
</style>
