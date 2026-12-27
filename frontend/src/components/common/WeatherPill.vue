<script setup lang="ts">
import { computed } from 'vue'
import { Cloud, CloudRain, Sun, Wind, CloudFog, Snowflake } from 'lucide-vue-next'
import { useStudioStore } from '@/stores/studio'

withDefaults(defineProps<{ variant?: 'pill' | 'bar' }>(), { variant: 'pill' })
const studio = useStudioStore()

const icon = computed(() => {
  const w = studio.weather
  if (!w) return Cloud
  if (/雪/.test(w.condition_zh)) return Snowflake
  if (w.is_rainy) return CloudRain
  if (/雾/.test(w.condition_zh)) return CloudFog
  if (w.is_windy) return Wind
  if (/晴/.test(w.condition_zh)) return Sun
  return Cloud
})
</script>

<template>
  <div v-if="variant === 'pill'" class="wx-pill" :title="studio.weather?.tier_info?.advice">
    <component :is="icon" :size="14" :stroke-width="1.5" />
    <template v-if="studio.weather">
      <span class="city">{{ studio.weather.city }}</span>
      <span class="num t">{{ Math.round(studio.weather.temp_c) }}°</span>
      <span class="cond">{{ studio.weather.condition_zh }}</span>
    </template>
    <span v-else class="cond">{{ studio.weatherError ? '天气离线' : '获取天气…' }}</span>
  </div>
  <div v-else class="wx-bar">
    <component :is="icon" :size="18" :stroke-width="1.5" class="ic" />
    <div v-if="studio.weather" class="wx-main">
      <div class="row1">
        <span class="num big">{{ Math.round(studio.weather.temp_c) }}°</span>
        <span class="cond">{{ studio.weather.city }} · {{ studio.weather.condition_zh }}</span>
      </div>
      <div class="row2 num">
        体感 {{ Math.round(studio.weather.feels_like_c) }}° · {{ Math.round(studio.weather.temp_min_c) }}–{{
          Math.round(studio.weather.temp_max_c)
        }}° · 降雨 {{ studio.weather.rain_prob }}%
      </div>
    </div>
    <div v-else class="wx-main muted">{{ studio.weatherError ? '天气暂不可用' : '获取天气…' }}</div>
    <span v-if="studio.weather?.tier_info" class="badge gold tier">{{ studio.weather.tier_info.label }}</span>
  </div>
</template>

<style scoped>
.wx-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 12px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: rgba(255, 255, 255, 0.6);
  font-size: 12px;
  color: var(--ink-2);
  white-space: nowrap;
}
.wx-pill .t {
  color: var(--ink);
  font-weight: 500;
}
.wx-pill .cond {
  color: var(--ink-3);
}
.wx-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 14px;
  border-radius: var(--r-md);
  background: var(--white);
  border: 1px solid var(--line);
}
.ic {
  color: var(--cocoa);
  flex: none;
}
.wx-main {
  flex: 1;
  min-width: 0;
}
.row1 {
  display: flex;
  align-items: baseline;
  gap: 8px;
}
.big {
  font-size: 20px;
  font-weight: 500;
  line-height: 1;
}
.row1 .cond {
  font-size: 12.5px;
  color: var(--ink-2);
}
.row2 {
  font-size: 10.5px;
  color: var(--ink-3);
  margin-top: 3px;
}
.tier {
  flex: none;
}
</style>
