<script setup lang="ts">
import { computed, ref } from 'vue'
import { Search } from 'lucide-vue-next'
import CategoryChips from '@/components/common/CategoryChips.vue'
import ItemTile from '@/components/common/ItemTile.vue'
import ModalDialog from '@/components/common/ModalDialog.vue'
import ItemEditor from '@/components/wardrobe/ItemEditor.vue'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'
import type { CategoryKey } from '@/types'
import { CATEGORIES, categoryOf, inCategory } from '@/utils/catalog'

const studio = useStudioStore()
const ui = useUiStore()
const cat = ref<CategoryKey>('all')
const q = ref('')
const openId = ref<string | null>(null)

const counts = computed(() => {
  const c: Partial<Record<CategoryKey, number>> = { all: studio.wardrobe.length }
  CATEGORIES.forEach((x) => x.key !== 'all' && (c[x.key] = 0))
  studio.wardrobe.forEach((i) => {
    const k = categoryOf(i)
    c[k] = (c[k] ?? 0) + 1
  })
  return c
})
const list = computed(() => {
  const n = q.value.trim().toLowerCase()
  return studio.wardrobe.filter((i) => inCategory(i, cat.value) && (!n || i.name.toLowerCase().includes(n)))
})
const openItem = computed(() => (openId.value ? studio.itemById(openId.value) : undefined))
const review = computed(() => studio.wardrobe.filter((i) => i.provenance?.needs_review).length)
</script>

<template>
  <div class="page">
    <header class="p-head">
      <div>
        <span class="eyebrow">Wardrobe Archive</span>
        <h1 class="h-display">衣橱 <span class="num cnt">{{ studio.wardrobe.length }}</span></h1>
        <p class="muted sub">
          每件单品都已抠图并测色，置于石材展台。
          <span v-if="review" class="badge gold">{{ review }} 件待确认属性</span>
        </p>
      </div>
      <label class="search">
        <Search :size="14" :stroke-width="1.5" />
        <input v-model="q" placeholder="搜索单品" />
      </label>
    </header>
    <CategoryChips v-model="cat" :counts="counts" />
    <div class="grid">
      <ItemTile v-for="it in list" :key="it.id" :item="it" size="lg" :active="studio.isPlaced(it.id)" @select="openId = $event" />
    </div>
    <p v-if="!list.length" class="empty">这个分类暂无单品 · 点右上角「录入衣物」</p>

    <ModalDialog :open="!!openItem" :title="openItem?.name" :width="620" @close="openId = null">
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
.p-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 20px;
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
  display: flex;
  align-items: center;
  gap: 8px;
}
.search {
  display: flex;
  align-items: center;
  gap: 7px;
  width: 240px;
  height: 38px;
  padding: 0 14px;
  border-radius: 999px;
  border: 1px solid var(--line-2);
  background: var(--white);
  color: var(--ink-3);
}
.search:focus-within {
  border-color: var(--ink);
}
.search input {
  flex: 1;
  border: 0;
  outline: none;
  background: transparent;
  font-size: 13px;
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(176px, 1fr));
  gap: 22px 16px;
}
</style>
