<script setup lang="ts">
import { computed, ref } from 'vue'
import { Search } from 'lucide-vue-next'
import CategoryChips from '@/components/common/CategoryChips.vue'
import ItemTile from '@/components/common/ItemTile.vue'
import { useStudioStore } from '@/stores/studio'
import type { CategoryKey } from '@/types'
import { CATEGORIES, categoryOf, inCategory } from '@/utils/catalog'

withDefaults(defineProps<{ columns?: number; scrollChips?: boolean }>(), { columns: 3 })
const emit = defineEmits<{ picked: [id: string] }>()

const studio = useStudioStore()
const source = ref<'wardrobe' | 'wishlist'>('wardrobe')
const cat = ref<CategoryKey>('all')
const q = ref('')

const pool = computed(() => (source.value === 'wardrobe' ? studio.wardrobe : studio.wishlist))
const counts = computed(() => {
  const c: Partial<Record<CategoryKey, number>> = { all: pool.value.length }
  CATEGORIES.forEach((x) => {
    if (x.key !== 'all') c[x.key] = 0
  })
  pool.value.forEach((i) => {
    const k = categoryOf(i)
    c[k] = (c[k] ?? 0) + 1
  })
  return c
})
const list = computed(() => {
  const needle = q.value.trim().toLowerCase()
  return pool.value.filter(
    (i) => inCategory(i, cat.value) && (!needle || i.name.toLowerCase().includes(needle) || i.id.includes(needle)),
  )
})

function pick(id: string) {
  studio.toggleOnCanvas(id)
  emit('picked', id)
}
</script>

<template>
  <div class="picker">
    <div class="src-row">
      <div class="seg" role="tablist">
        <button :class="{ on: source === 'wardrobe' }" @click="source = 'wardrobe'">
          我的衣橱 <span class="num">{{ studio.wardrobe.length }}</span>
        </button>
        <button :class="{ on: source === 'wishlist' }" @click="source = 'wishlist'">
          虚拟待购 <span class="num">{{ studio.wishlist.length }}</span>
        </button>
      </div>
      <label class="search">
        <Search :size="13" :stroke-width="1.5" />
        <input v-model="q" placeholder="搜索" />
      </label>
    </div>
    <CategoryChips v-model="cat" :counts="counts" :scroll="scrollChips" />
    <div class="grid" :style="{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }">
      <ItemTile
        v-for="it in list"
        :key="it.id"
        :item="it"
        size="sm"
        :active="studio.isPlaced(it.id)"
        @select="pick"
      />
    </div>
    <p v-if="!list.length" class="empty">这个分类下暂无单品</p>
  </div>
</template>

<style scoped>
.picker {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.src-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.seg {
  flex: 1;
  display: grid;
  grid-template-columns: 1fr 1fr;
  padding: 3px;
  border-radius: 999px;
  background: rgba(20, 19, 18, 0.05);
}
.seg button {
  height: 28px;
  border-radius: 999px;
  font-size: 12px;
  color: var(--ink-3);
  transition: all 0.2s var(--ease);
}
.seg button .num {
  font-size: 10px;
  opacity: 0.6;
}
.seg button.on {
  background: var(--white);
  color: var(--ink);
  box-shadow: 0 1px 3px rgba(20, 19, 18, 0.1);
}
.search {
  display: flex;
  align-items: center;
  gap: 5px;
  width: 88px;
  height: 34px;
  padding: 0 10px;
  border-radius: 999px;
  border: 1px solid var(--line);
  color: var(--ink-3);
  transition: width 0.25s var(--ease), border-color 0.2s;
}
.search:focus-within {
  width: 130px;
  border-color: var(--ink);
}
.search input {
  width: 100%;
  border: 0;
  outline: none;
  background: transparent;
  font-size: 12px;
}
.grid {
  display: grid;
  gap: 10px 8px;
}
</style>
