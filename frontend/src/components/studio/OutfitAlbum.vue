<script setup lang="ts">
import { X } from 'lucide-vue-next'
import MiniCollage from './MiniCollage.vue'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'
import type { Outfit } from '@/types'

defineEmits<{ open: [o: Outfit] }>()
const studio = useStudioStore()
const ui = useUiStore()

async function remove(o: Outfit) {
  if (!confirm(`删除画册「${o.title}」？`)) return
  try {
    await studio.deleteOutfit(o.id)
    ui.toast('已删除')
  } catch (e) {
    ui.toast((e as Error).message, 'error')
  }
}
</script>

<template>
  <div class="album">
    <div v-if="!studio.outfits.length" class="none muted">还没有保存的画册 · 搭好后点「存入画册」</div>
    <div
      v-for="o in studio.outfits"
      :key="o.id"
      class="card-o"
      role="button"
      tabindex="0"
      @click="studio.loadOutfit(o); $emit('open', o)"
      @keydown.enter="studio.loadOutfit(o)"
    >
      <MiniCollage :items="o.items" />
      <div class="cap">
        <span class="t">{{ o.title }}</span>
        <span class="num d">{{ (o.created_at || '').slice(5, 10) }}</span>
      </div>
      <button class="del" aria-label="删除" @click.stop="remove(o)"><X :size="11" :stroke-width="1.75" /></button>
    </div>
  </div>
</template>

<style scoped>
.album {
  display: flex;
  gap: 10px;
  overflow-x: auto;
  padding: 2px 2px 6px;
  scroll-snap-type: x proximity;
}
.none {
  font-size: 12px;
  padding: 18px 4px;
}
.card-o {
  position: relative;
  flex: none;
  width: 104px;
  border-radius: var(--r-sm);
  overflow: hidden;
  background: var(--white);
  border: 1px solid var(--line);
  cursor: pointer;
  scroll-snap-align: start;
  transition: transform 0.2s var(--ease), box-shadow 0.2s var(--ease);
}
.card-o:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-float);
}
.cap {
  display: flex;
  justify-content: space-between;
  gap: 4px;
  padding: 6px 7px 7px;
  border-top: 1px solid var(--line);
}
.t {
  font-size: 10.5px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  color: var(--ink-2);
}
.d {
  flex: none;
  font-size: 9.5px;
  color: var(--ink-4);
}
.del {
  position: absolute;
  top: 5px;
  right: 5px;
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.9);
  color: var(--ink-2);
  opacity: 0;
  transition: opacity 0.18s;
}
.card-o:hover .del {
  opacity: 1;
}
@media (hover: none) {
  .del {
    opacity: 0.85;
  }
}
</style>
