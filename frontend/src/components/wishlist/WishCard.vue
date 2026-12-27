<script setup lang="ts">
import { ref } from 'vue'
import { LayoutGrid, PackageCheck, Ruler, ShieldAlert, Loader2 } from 'lucide-vue-next'
import type { Item } from '@/types'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'
import { cutoutOf } from '@/utils/catalog'

const props = defineProps<{ item: Item }>()
const emit = defineEmits<{ tried: []; open: [id: string] }>()
const studio = useStudioStore()
const ui = useUiStore()
const busy = ref(false)

async function tryOn() {
  const pair = props.item.wishlist_meta?.recommended_pair_ids ?? []
  const ids = Array.from(new Set([props.item.id, ...pair]))
  const ok = await studio.loadIds(ids, `添置推演 · ${props.item.name}`)
  if (ok) {
    ui.toast('整套已载入画布试穿', 'success')
    emit('tried')
  }
}
async function promote() {
  if (!confirm(`确认「${props.item.name}」已购入，移入衣橱？`)) return
  busy.value = true
  try {
    await studio.promote(props.item.id)
  } catch (e) {
    ui.toast((e as Error).message, 'error')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <article class="wcard">
    <button class="stage stone" @click="emit('open', item.id)">
      <img class="garment" :src="cutoutOf(item)" :alt="item.name" loading="lazy" />
      <span class="prio serif" :class="{ top: item.wishlist_meta?.priority === 'S+' }">{{ item.wishlist_meta?.priority ?? '—' }}</span>
      <span v-if="item.wishlist_meta?.batch" class="batch num">BATCH {{ String(item.wishlist_meta.batch).padStart(2, '0') }}</span>
    </button>
    <div class="body">
      <h4 class="name">{{ item.name }}</h4>
      <div v-if="item.wishlist_meta?.target_specs?.length" class="specs">
        <span v-for="s in item.wishlist_meta.target_specs" :key="s" class="spec num">
          <Ruler :size="10" :stroke-width="1.5" />{{ s }}
        </span>
      </div>
      <p v-if="item.wishlist_meta?.unlocks_reason" class="reason">{{ item.wishlist_meta.unlocks_reason }}</p>
      <p v-if="item.wishlist_meta?.avoid_pitfalls?.length" class="pit">
        <ShieldAlert :size="11" :stroke-width="1.5" />{{ item.wishlist_meta.avoid_pitfalls.join(' · ') }}
      </p>
      <div class="acts">
        <button class="btn btn-ink btn-sm" @click="tryOn"><LayoutGrid :size="13" :stroke-width="1.5" />整套上画布试穿</button>
        <button class="btn btn-line btn-sm" :disabled="busy" @click="promote">
          <Loader2 v-if="busy" :size="13" class="spin" /><PackageCheck v-else :size="13" :stroke-width="1.5" />已购入库
        </button>
      </div>
    </div>
  </article>
</template>

<style scoped>
.wcard {
  display: flex;
  flex-direction: column;
  border-radius: var(--r-lg);
  background: var(--white);
  border: 1px solid var(--line);
  overflow: hidden;
  transition: box-shadow 0.25s var(--ease), transform 0.25s var(--ease);
}
.wcard:hover {
  box-shadow: var(--shadow-float);
}
.stage {
  position: relative;
  aspect-ratio: 4 / 3.3;
  display: grid;
  place-items: center;
}
.stage img {
  max-width: 64%;
  max-height: 78%;
  object-fit: contain;
}
.prio {
  position: absolute;
  top: 10px;
  left: 12px;
  font-size: 26px;
  font-weight: 600;
  line-height: 1;
  color: var(--ink-2);
}
.prio.top {
  color: var(--cocoa);
}
.batch {
  position: absolute;
  top: 14px;
  right: 12px;
  font-size: 9.5px;
  letter-spacing: 0.14em;
  color: var(--ink-4);
}
.body {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px 14px 14px;
  flex: 1;
}
.name {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.35;
}
.specs {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.spec {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 8px;
  border-radius: 999px;
  background: var(--paper);
  border: 1px solid var(--line);
  font-size: 10.5px;
  color: var(--ink-2);
}
.reason {
  margin: 0;
  font-size: 12px;
  line-height: 1.55;
  color: var(--ink-2);
}
.pit {
  margin: 0;
  display: flex;
  gap: 5px;
  font-size: 11.5px;
  line-height: 1.5;
  color: var(--warn);
}
.pit svg {
  flex: none;
  margin-top: 3px;
}
.acts {
  display: grid;
  grid-template-columns: 1.3fr 1fr;
  gap: 6px;
  margin-top: auto;
  padding-top: 4px;
}
</style>
