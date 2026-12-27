<script setup lang="ts">
import { computed } from 'vue'
import type { Recommendation } from '@/types'
import { useStudioStore } from '@/stores/studio'
import { ROUTE_META, thumbOf } from '@/utils/catalog'

const props = defineProps<{ rec: Recommendation; active?: boolean; variant?: 'card' | 'pill' }>()
defineEmits<{ select: [] }>()
const studio = useStudioStore()

const meta = computed(() => ROUTE_META[props.rec.tier] ?? { letter: '·', label: props.rec.title })
const thumbs = computed(() =>
  props.rec.item_ids
    .map((id) => studio.itemById(id))
    .filter((i): i is NonNullable<typeof i> => !!i)
    .slice(0, 5),
)
const subtitle = computed(() => props.rec.title.replace(/^[A-D]\s*·\s*/, ''))
</script>

<template>
  <button v-if="variant === 'pill'" class="pill" :class="{ active }" @click="$emit('select')">
    <span class="letter serif">{{ meta.letter }}</span>
    <span class="pl-body">
      <span class="pl-title">{{ meta.label }}</span>
      <span class="num pl-score">{{ Math.round(rec.score) }}</span>
    </span>
    <span v-if="rec.wishlist_ids.length" class="pl-wish num">+{{ rec.wishlist_ids.length }}</span>
  </button>

  <button v-else class="route" :class="{ active }" @click="$emit('select')">
    <div class="r-head">
      <span class="letter serif">{{ meta.letter }}</span>
      <div class="r-titles">
        <span class="r-title">{{ subtitle }}</span>
        <span class="r-sub">{{ rec.subtitle }}</span>
      </div>
      <span class="num r-score">{{ Math.round(rec.score) }}</span>
    </div>
    <div class="r-thumbs">
      <span v-for="it in thumbs" :key="it.id" class="r-thumb" :class="{ wish: it.is_wishlist }">
        <img :src="thumbOf(it)" :alt="it.name" loading="lazy" />
      </span>
      <span v-if="rec.wishlist_ids.length" class="badge gold r-wish">待购 {{ rec.wishlist_ids.length }}</span>
    </div>
  </button>
</template>

<style scoped>
.route {
  display: flex;
  flex-direction: column;
  gap: 10px;
  width: 100%;
  padding: 12px 12px 10px;
  text-align: left;
  border-radius: var(--r-md);
  border: 1px solid var(--line);
  background: var(--white);
  transition: border-color 0.2s var(--ease), box-shadow 0.2s var(--ease), transform 0.2s var(--ease);
}
.route:hover {
  border-color: var(--line-2);
  transform: translateY(-1px);
}
.route.active {
  border-color: var(--ink);
  box-shadow: 0 0 0 1px var(--ink) inset, var(--shadow-float);
}
.r-head {
  display: flex;
  align-items: center;
  gap: 10px;
}
.letter {
  display: grid;
  place-items: center;
  flex: none;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  border: 1px solid var(--line-2);
  font-size: 17px;
  font-weight: 600;
  color: var(--cocoa);
}
.active .letter {
  background: var(--ink);
  border-color: var(--ink);
  color: var(--paper);
}
.r-titles {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.r-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
}
.r-sub {
  font-size: 11px;
  color: var(--ink-3);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.r-score {
  font-size: 18px;
  font-weight: 500;
}
.r-thumbs {
  display: flex;
  align-items: center;
  gap: 4px;
}
.r-thumb {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  background: var(--stone);
  display: grid;
  place-items: center;
  overflow: hidden;
}
.r-thumb.wish {
  box-shadow: 0 0 0 1px var(--gold) inset;
}
.r-thumb img {
  width: 84%;
  height: 84%;
  object-fit: contain;
  filter: drop-shadow(0 2px 2px rgba(40, 30, 20, 0.16));
}
.r-wish {
  margin-left: auto;
}

/* mobile pill */
.pill {
  flex: none;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 44px;
  padding: 0 14px 0 6px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--white);
  transition: all 0.2s var(--ease);
}
.pill .letter {
  width: 32px;
  height: 32px;
}
.pill.active {
  background: var(--ink);
  border-color: var(--ink);
  color: var(--paper);
}
.pill.active .letter {
  background: var(--paper);
  color: var(--ink);
  border-color: transparent;
}
.pl-body {
  display: flex;
  flex-direction: column;
  line-height: 1.15;
  text-align: left;
}
.pl-title {
  font-size: 12.5px;
  font-weight: 600;
}
.pl-score {
  font-size: 10.5px;
  opacity: 0.6;
}
.pl-wish {
  font-size: 10px;
  color: var(--gold);
}
</style>
