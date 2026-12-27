<script setup lang="ts">
import { computed } from 'vue'
import { Check, Sparkles } from 'lucide-vue-next'
import type { Item } from '@/types'
import { primaryHex, thumbOf } from '@/utils/catalog'

const props = withDefaults(
  defineProps<{ item: Item; active?: boolean; size?: 'sm' | 'md' | 'lg'; showMeta?: boolean }>(),
  { size: 'md', showMeta: true },
)
defineEmits<{ select: [id: string] }>()

const priority = computed(() => props.item.wishlist_meta?.priority)
const laundryState = computed(() => {
  const inv = props.item.inventory
  if (inv?.status === 'laundry') return '在洗'
  if (inv?.needs_wash) return '待洗'
  return ''
})
</script>

<template>
  <button class="tile" :class="[size, { active, dim: laundryState === '在洗' }]" :title="item.name" @click="$emit('select', item.id)">
    <div class="stage stone">
      <img class="garment" :src="thumbOf(item)" :alt="item.name" loading="lazy" decoding="async" />
      <span v-if="item.is_wishlist" class="tag-virtual">
        <Sparkles :size="9" :stroke-width="1.75" />
        {{ priority || '待购' }}
      </span>
      <span v-else-if="laundryState" class="tag-laundry" :class="{ washing: laundryState === '在洗' }">
        {{ laundryState }}
      </span>
      <span v-if="active" class="tick"><Check :size="11" :stroke-width="2" /></span>
    </div>
    <div v-if="showMeta" class="meta">
      <span class="dot" :style="{ background: primaryHex(item) }" />
      <span class="name">{{ item.name }}</span>
    </div>
  </button>
</template>

<style scoped>
.tile {
  display: flex;
  flex-direction: column;
  gap: 6px;
  text-align: left;
  min-width: 0;
}
.stage {
  position: relative;
  aspect-ratio: 1 / 1.08;
  border-radius: var(--r-md);
  border: 1px solid transparent;
  display: grid;
  place-items: center;
  overflow: hidden;
  transition: border-color 0.18s var(--ease), transform 0.22s var(--ease), box-shadow 0.22s var(--ease);
}
.lg .stage {
  aspect-ratio: 3 / 3.5;
}
.stage img {
  width: 78%;
  height: 78%;
  object-fit: contain;
  transition: transform 0.4s var(--ease);
}
.tile:hover .stage img {
  transform: translateY(-2px) scale(1.025);
}
.tile.active .stage {
  border-color: var(--ink);
  box-shadow: 0 0 0 1px var(--ink) inset;
}
.tag-virtual {
  position: absolute;
  top: 6px;
  left: 6px;
  display: inline-flex;
  align-items: center;
  gap: 3px;
  height: 17px;
  padding: 0 6px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.85);
  color: var(--cocoa);
  font-family: var(--mono);
  font-size: 9.5px;
  font-weight: 600;
  letter-spacing: 0.04em;
}
.tag-laundry {
  position: absolute;
  top: 6px;
  left: 6px;
  display: inline-flex;
  align-items: center;
  height: 17px;
  padding: 0 6px;
  border-radius: 999px;
  background: rgba(154, 74, 50, 0.14);
  color: var(--warn);
  font-size: 9.5px;
  font-weight: 600;
}
.tag-laundry.washing {
  background: rgba(20, 19, 18, 0.72);
  color: var(--paper);
}
.tile.dim .stage img {
  opacity: 0.55;
}
.tick {
  position: absolute;
  top: 6px;
  right: 6px;
  display: grid;
  place-items: center;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: var(--ink);
  color: var(--paper);
}
.meta {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  padding: 0 2px;
}
.dot {
  flex: none;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  box-shadow: 0 0 0 1px rgba(20, 19, 18, 0.12);
}
.name {
  font-size: 11.5px;
  color: var(--ink-2);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.sm .name {
  font-size: 11px;
}
.lg .name {
  font-size: 12.5px;
}
</style>
