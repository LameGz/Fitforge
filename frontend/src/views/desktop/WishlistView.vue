<script setup lang="ts">
import { computed, ref } from 'vue'
import CategoryChips from '@/components/common/CategoryChips.vue'
import ModalDialog from '@/components/common/ModalDialog.vue'
import WishCard from '@/components/wishlist/WishCard.vue'
import ItemEditor from '@/components/wardrobe/ItemEditor.vue'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'
import type { CategoryKey } from '@/types'
import { PRIORITY_RANK, inCategory } from '@/utils/catalog'

const props = defineProps<{ mobile?: boolean }>()
const emit = defineEmits<{ tried: [] }>()
const studio = useStudioStore()
const ui = useUiStore()
const batch = ref<number | 'all'>('all')
const cat = ref<CategoryKey>('all')
const openId = ref<string | null>(null)

const batches = computed(() =>
  Array.from(new Set(studio.wishlist.map((i) => i.wishlist_meta?.batch).filter((b): b is number => typeof b === 'number'))).sort(),
)
const list = computed(() =>
  studio.wishlist
    .filter((i) => (batch.value === 'all' || i.wishlist_meta?.batch === batch.value) && inCategory(i, cat.value))
    .sort(
      (a, b) =>
        (PRIORITY_RANK[a.wishlist_meta?.priority ?? ''] ?? 9) - (PRIORITY_RANK[b.wishlist_meta?.priority ?? ''] ?? 9),
    ),
)
const openItem = computed(() => (openId.value ? studio.itemById(openId.value) : undefined))

function onTried() {
  if (props.mobile) emit('tried')
  else ui.desktopTab = 'studio'
}
</script>

<template>
  <div class="page" :class="{ mobile }">
    <header v-if="!mobile" class="p-head">
      <span class="eyebrow">Acquisition Room</span>
      <h1 class="h-display">添置决策室 <span class="num cnt">{{ studio.wishlist.length }}</span></h1>
      <p class="muted sub">每件待购都附尺码硬参数与避坑提示；先整套上画布虚拟试穿，确认能解锁新搭配再下单。</p>
    </header>
    <div class="filters">
      <div class="chip-row" :class="{ scroll: mobile }">
        <button class="chip gold" :class="{ on: batch === 'all' }" @click="batch = 'all'">全部批次</button>
        <button v-for="b in batches" :key="b" class="chip gold" :class="{ on: batch === b }" @click="batch = b">第 {{ b }} 批</button>
      </div>
      <CategoryChips v-model="cat" :scroll="mobile" />
    </div>
    <div class="grid">
      <WishCard v-for="it in list" :key="it.id" :item="it" @tried="onTried" @open="openId = $event" />
    </div>
    <p v-if="!list.length" class="empty">没有符合条件的待购单品</p>

    <ModalDialog v-if="!mobile" :open="!!openItem" :title="openItem?.name" :width="620" @close="openId = null">
      <ItemEditor v-if="openItem" :item="openItem" @done="openId = null" @to-canvas="openId = null; ui.desktopTab = 'studio'" />
    </ModalDialog>
  </div>
</template>

<style scoped>
.page {
  max-width: 1320px;
  margin: 0 auto;
  padding: 28px 32px 48px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.page.mobile {
  padding: 0;
  gap: 14px;
}
.h-display {
  margin-top: 6px;
}
.cnt {
  font-size: 15px;
  color: var(--ink-3);
  vertical-align: super;
}
.sub {
  margin: 8px 0 0;
  font-size: 13px;
  max-width: 640px;
}
.filters {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 16px;
}
.mobile .grid {
  grid-template-columns: 1fr;
  gap: 12px;
}
</style>
