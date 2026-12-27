<script setup lang="ts">
import { computed, ref } from 'vue'
import { Eye, Plus, WashingMachine } from 'lucide-vue-next'
import CategoryChips from '@/components/common/CategoryChips.vue'
import ItemTile from '@/components/common/ItemTile.vue'
import BottomSheet from '@/components/common/BottomSheet.vue'
import UploadForm from '@/components/wardrobe/UploadForm.vue'
import ItemEditor from '@/components/wardrobe/ItemEditor.vue'
import { useStudioStore } from '@/stores/studio'
import { useSessionStore } from '@/stores/session'
import { useCriticStore } from '@/stores/critic'
import { useDailyStore } from '@/stores/daily'
import { useUiStore } from '@/stores/ui'
import type { CategoryKey } from '@/types'
import { inCategory } from '@/utils/catalog'

const studio = useStudioStore()
const session = useSessionStore()
const critic = useCriticStore()
const daily = useDailyStore()
const ui = useUiStore()
const cat = ref<CategoryKey>('all')
const onlyLaundry = ref(false)
const uploadOpen = ref(false)
const openId = ref<string | null>(null)

const sourceItems = computed(() => (session.isDemo ? critic.activeArchetype?.items ?? [] : studio.wardrobe))

const list = computed(() =>
  sourceItems.value.filter((i) => {
    if (!inCategory(i, cat.value)) return false
    if (onlyLaundry.value && !session.isDemo) {
      return i.inventory?.status === 'laundry' || Boolean(i.inventory?.needs_wash)
    }
    return true
  }),
)

const cols = computed(() => {
  const a: typeof list.value = []
  const b: typeof list.value = []
  list.value.forEach((it, i) => (i % 2 ? b : a).push(it))
  return [a, b]
})
const openItem = computed(() => (openId.value && !session.isDemo ? studio.itemById(openId.value) : undefined))

function onSelect(id: string) {
  if (session.isDemo) {
    critic.toggleDemoItem(id)
    ui.toast('已更新体验套装单品，点下方按钮立刻验收')
    return
  }
  openId.value = id
}

function toCanvas() {
  openId.value = null
  ui.mobileTab = 'today'
}

async function inspectDemoNow() {
  ui.mobileTab = 'critic'
  await critic.runDemoCritique()
}
</script>

<template>
  <div class="m-wrap">
    <div class="m-page">
      <header class="m-head">
        <div>
          <span class="eyebrow">{{ session.isDemo ? 'Demo Wardrobe · 原创插画' : 'Wardrobe' }}</span>
          <h1 class="serif title">
            衣橱 <span class="num cnt">{{ sourceItems.length }}</span>
          </h1>
        </div>
        <button
          v-if="!session.isDemo"
          class="chip"
          :class="{ on: onlyLaundry }"
          @click="onlyLaundry = !onlyLaundry"
        >
          <WashingMachine :size="12" />待洗/在洗
        </button>
      </header>
      <div class="sticky-chips">
        <CategoryChips v-model="cat" scroll />
      </div>

      <div class="masonry">
        <div v-for="(col, ci) in cols" :key="ci" class="mcol" :class="{ offset: ci === 1 }">
          <ItemTile
            v-for="it in col"
            :key="it.id"
            :item="it"
            size="lg"
            :active="session.isDemo ? critic.demoSelectedIds.includes(it.id) : studio.isPlaced(it.id)"
            @select="onSelect"
          />
        </div>
      </div>
      <p v-if="!list.length" class="empty">这个分类暂无单品</p>
    </div>

    <button v-if="session.isDemo" class="fab" @click="inspectDemoNow">
      <Eye :size="18" :stroke-width="1.75" />验收所选（{{ critic.demoSelectedIds.length }} 件）
    </button>
    <button v-else class="fab" @click="uploadOpen = true">
      <Plus :size="18" :stroke-width="1.75" />拍照入库
    </button>

    <BottomSheet
      v-if="!session.isDemo"
      :open="uploadOpen"
      title="拍照入库"
      subtitle="后置摄像头直拍，或相册多选"
      height="tall"
      @close="uploadOpen = false"
    >
      <UploadForm mobile @done="uploadOpen = false" />
    </BottomSheet>

    <BottomSheet v-if="!session.isDemo" :open="!!openItem" :title="openItem?.name" height="tall" @close="openId = null">
      <div v-if="openItem" class="ed-wrap">
        <div class="laundry-bar">
          <span class="muted">洗护状态：{{ openItem.inventory?.status === 'laundry' ? '清洗中' : '可用' }}</span>
          <button
            class="btn btn-line btn-sm"
            @click="daily.setLaundry(openItem.id, openItem.inventory?.status !== 'laundry')"
          >
            {{ openItem.inventory?.status === 'laundry' ? '已洗归位' : '丢进脏衣篮' }}
          </button>
        </div>
        <ItemEditor :item="openItem" @done="openId = null" @to-canvas="toCanvas" />
      </div>
    </BottomSheet>
  </div>
</template>

<style scoped>
.m-wrap {
  position: absolute;
  inset: 0;
}
.m-page {
  position: absolute;
  inset: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 12px 16px 96px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.m-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
}
.title {
  margin: 2px 0 0;
  font-size: 30px;
  line-height: 1;
}
.cnt {
  font-size: 13px;
  color: var(--ink-3);
  vertical-align: super;
}
.sticky-chips {
  position: sticky;
  top: -12px;
  z-index: 5;
  margin: 0 -16px;
  padding: 8px 16px;
  background: linear-gradient(var(--paper) 78%, rgba(246, 244, 239, 0));
}
.masonry {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  align-items: start;
}
.mcol {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.mcol.offset {
  padding-top: 28px;
}
.fab {
  position: absolute;
  right: 16px;
  bottom: 16px;
  z-index: 30;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 50px;
  padding: 0 20px 0 16px;
  border-radius: 999px;
  background: var(--ink);
  color: var(--paper);
  font-size: 14px;
  font-weight: 500;
  box-shadow: 0 14px 30px -12px rgba(20, 19, 18, 0.6);
  transition: transform 0.15s var(--ease);
}
.fab:active {
  transform: scale(0.96);
}
.ed-wrap {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.laundry-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 12px;
  border-radius: var(--r-sm);
  background: var(--paper);
  font-size: 12px;
}
</style>
