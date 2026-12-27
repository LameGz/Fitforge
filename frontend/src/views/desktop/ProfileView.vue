<script setup lang="ts">
import ProfilePanel from '@/components/profile/ProfilePanel.vue'
</script>

<template>
  <div class="page">
    <header>
      <span class="eyebrow">Physique Dossier</span>
      <h1 class="h-display">体态档案</h1>
      <p class="muted sub">真实围度驱动规则引擎的比例、肩线与裤型硬约束。</p>
    </header>
    <ProfilePanel />
  </div>
</template>

<style scoped>
.page {
  max-width: 1240px;
  margin: 0 auto;
  padding: 28px 32px 48px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}
.h-display {
  margin-top: 6px;
}
.sub {
  margin: 8px 0 0;
  font-size: 13px;
}
</style>
