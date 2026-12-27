<script setup lang="ts">
import WishlistView from '@/views/desktop/WishlistView.vue'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'

const studio = useStudioStore()
const ui = useUiStore()
</script>

<template>
  <div class="m-page">
    <header>
      <span class="eyebrow">Acquisition Room</span>
      <h1 class="serif title">添置 <span class="num cnt">{{ studio.wishlist.length }}</span></h1>
      <p class="muted sub">整套上画布虚拟试穿，确认能解锁新搭配再下单。</p>
    </header>
    <WishlistView mobile @tried="ui.mobileOverlay = null; ui.mobileTab = 'today'" />
  </div>
</template>

<style scoped>
.m-page {
  position: absolute;
  inset: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: calc(10px + var(--safe-t)) 16px 28px;
  display: flex;
  flex-direction: column;
  gap: 14px;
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
.sub {
  margin: 6px 0 0;
  font-size: 12.5px;
}
</style>
