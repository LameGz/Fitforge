<script setup lang="ts">
defineProps<{ label?: string; hint?: string }>()
const model = defineModel<boolean>({ required: true })
</script>

<template>
  <label class="toggle" :class="{ on: model }">
    <span class="txt">
      <span class="lbl">{{ label }}<slot /></span>
      <span v-if="hint" class="hint">{{ hint }}</span>
    </span>
    <input v-model="model" type="checkbox" class="sr" />
    <span class="track" aria-hidden="true"><span class="knob" /></span>
  </label>
</template>

<style scoped>
.toggle {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  cursor: pointer;
  user-select: none;
  min-height: 32px;
}
.txt {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.lbl {
  font-size: 13px;
  color: var(--ink);
}
.hint {
  font-size: 11.5px;
  color: var(--ink-3);
}
.sr {
  position: absolute;
  opacity: 0;
  pointer-events: none;
}
.track {
  flex: none;
  position: relative;
  width: 34px;
  height: 20px;
  border-radius: 999px;
  background: rgba(20, 19, 18, 0.14);
  transition: background 0.2s var(--ease);
}
.knob {
  position: absolute;
  top: 2px;
  left: 2px;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: var(--white);
  box-shadow: 0 1px 3px rgba(20, 19, 18, 0.25);
  transition: transform 0.24s var(--ease-spring);
}
.toggle.on .track {
  background: var(--ink);
}
.toggle.on .knob {
  transform: translateX(14px);
}
.sr:focus-visible + .track {
  outline: 1.5px solid var(--gold);
  outline-offset: 2px;
}
</style>
