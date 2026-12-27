<script setup lang="ts">
import type { CategoryKey } from '@/types'
import { CATEGORIES } from '@/utils/catalog'

defineProps<{ counts?: Partial<Record<CategoryKey, number>>; scroll?: boolean }>()
const model = defineModel<CategoryKey>({ required: true })
</script>

<template>
  <div class="chip-row" :class="{ scroll }" role="tablist">
    <button
      v-for="c in CATEGORIES"
      :key="c.key"
      class="chip"
      :class="{ on: model === c.key }"
      role="tab"
      :aria-selected="model === c.key"
      @click="model = c.key"
    >
      {{ c.label }}
      <span v-if="counts && counts[c.key] !== undefined" class="num cnt">{{ counts[c.key] }}</span>
    </button>
  </div>
</template>

<style scoped>
.cnt {
  font-size: 10px;
  opacity: 0.55;
}
</style>
