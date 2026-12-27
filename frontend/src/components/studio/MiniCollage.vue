<script setup lang="ts">
import { computed } from 'vue'
import type { Placement } from '@/types'
import { useStudioStore } from '@/stores/studio'
import { thumbOf } from '@/utils/catalog'
import { PIECE_BASE } from '@/utils/poster'

const props = defineProps<{ items: Placement[] }>()
const studio = useStudioStore()

const pieces = computed(() =>
  [...props.items]
    .sort((a, b) => a.z - b.z)
    .map((p) => ({ p, item: studio.itemById(p.item_id) }))
    .filter((x): x is { p: Placement; item: NonNullable<typeof x.item> } => !!x.item),
)
</script>

<template>
  <div class="mini">
    <img
      v-for="{ p, item } in pieces"
      :key="p.item_id"
      :src="thumbOf(item)"
      :alt="item.name"
      loading="lazy"
      :style="{
        left: `${p.x * 100}%`,
        top: `${p.y * 100}%`,
        width: `${PIECE_BASE * p.scale * 100}%`,
        zIndex: p.z,
        transform: `translate(-50%, -50%) rotate(${p.rotation}deg)`,
      }"
    />
  </div>
</template>

<style scoped>
.mini {
  position: relative;
  aspect-ratio: 3 / 4;
  overflow: hidden;
  background: radial-gradient(110% 80% at 50% 40%, #fbfaf6 0%, #f4f1ea 60%, #ece8df 100%);
}
.mini img {
  position: absolute;
  height: auto;
  filter: drop-shadow(0 3px 4px rgba(40, 30, 20, 0.16));
  pointer-events: none;
}
</style>
