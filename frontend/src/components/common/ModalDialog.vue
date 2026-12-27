<script setup lang="ts">
import { watch, onBeforeUnmount } from 'vue'
import { X } from 'lucide-vue-next'

const props = withDefaults(defineProps<{ open: boolean; title?: string; width?: number }>(), { width: 560 })
const emit = defineEmits<{ close: [] }>()

function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape') emit('close')
}
watch(
  () => props.open,
  (o) => (o ? window.addEventListener('keydown', onKey) : window.removeEventListener('keydown', onKey)),
)
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="open" class="modal-scrim" @click.self="emit('close')">
        <section class="modal" role="dialog" aria-modal="true" :style="{ width: `min(${width}px, 94vw)` }">
          <header class="modal-head">
            <h3 class="h-section">{{ title }}</h3>
            <button class="icon-btn" aria-label="关闭" @click="emit('close')">
              <X :size="18" :stroke-width="1.5" />
            </button>
          </header>
          <div class="modal-body"><slot /></div>
          <footer v-if="$slots.footer" class="modal-foot"><slot name="footer" /></footer>
        </section>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.modal-scrim {
  position: fixed;
  inset: 0;
  z-index: 200;
  display: grid;
  place-items: center;
  padding: 24px;
  background: rgba(20, 19, 18, 0.28);
  backdrop-filter: blur(4px);
}
.modal {
  max-height: min(86vh, 820px);
  display: flex;
  flex-direction: column;
  background: var(--paper);
  border: 1px solid var(--line);
  border-radius: var(--r-xl);
  box-shadow: 0 30px 80px -30px rgba(20, 19, 18, 0.45);
  overflow: hidden;
}
.modal-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 18px 22px 10px;
}
.modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 4px 22px 20px;
}
.modal-foot {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  padding: 12px 22px 16px;
  border-top: 1px solid var(--line);
}
.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.22s var(--ease);
}
.modal-enter-active .modal,
.modal-leave-active .modal {
  transition: transform 0.28s var(--ease-spring);
}
.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}
.modal-enter-from .modal {
  transform: translateY(10px) scale(0.985);
}
</style>
