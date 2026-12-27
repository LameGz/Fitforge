<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { Camera, Loader2, Save } from 'lucide-vue-next'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'
import type { Profile } from '@/types'

defineProps<{ mobile?: boolean }>()
const studio = useStudioStore()
const ui = useUiStore()
const saving = ref(false)

const MEASURES: { key: keyof Profile; label: string; unit: string }[] = [
  { key: 'height_cm', label: '身高', unit: 'cm' },
  { key: 'weight_kg', label: '体重', unit: 'kg' },
  { key: 'shoulder_cm', label: '肩宽', unit: 'cm' },
  { key: 'chest_cm', label: '胸围', unit: 'cm' },
  { key: 'waist_cm', label: '腰围', unit: 'cm' },
  { key: 'hip_cm', label: '臀围', unit: 'cm' },
  { key: 'inseam_cm', label: '内长', unit: 'cm' },
  { key: 'thigh_cm', label: '大腿围', unit: 'cm' },
]
const SELECTS: { key: keyof Profile; label: string; options: [string, string][] }[] = [
  { key: 'shoulder_type', label: '肩型', options: [['narrow_sloped', '窄 / 溜肩'], ['balanced', '均衡'], ['broad', '宽肩']] },
  { key: 'torso_leg_ratio', label: '身腿比', options: [['short_legs', '上身略长'], ['balanced', '均衡'], ['long_legs', '腿长']] },
  { key: 'thigh_build', label: '腿部', options: [['slim', '纤细'], ['average', '均衡'], ['muscular', '健硕']] },
  { key: 'undertone', label: '肤色冷暖', options: [['cool', '冷调'], ['neutral', '中性'], ['warm', '暖调']] },
  { key: 'contrast', label: '明暗反差', options: [['low', '低'], ['medium', '中'], ['high', '高']] },
  { key: 'face_lines', label: '面部曲直', options: [['sharp', '硬朗'], ['balanced', '均衡'], ['soft', '柔和']] },
]
const METRIC_LABEL: Record<string, string> = {
  bmi: 'BMI',
  shoulder_to_height: '肩宽/身高',
  chest_minus_waist_cm: '胸腰差',
  waist_to_hip: '腰臀比',
  hip_minus_waist_cm: '臀腰差',
  thigh_cm: '大腿围',
  min_pant_thigh_flat_cm: '裤腿平铺下限',
  outseam_to_height: '外长/身高',
  inseam_to_height: '内长/身高',
}

const form = reactive<Record<string, string | number | null>>({})
watch(
  () => studio.profile,
  (p) => {
    if (!p) return
    MEASURES.forEach((m) => (form[m.key as string] = (p[m.key] as number | null) ?? null))
    SELECTS.forEach((s) => (form[s.key as string] = (p[s.key] as string) ?? s.options[1][0]))
    form.city = p.city ?? '南通'
    form.body_notes = p.body_notes ?? ''
  },
  { immediate: true },
)

const headline = computed(() => {
  const p = studio.profile
  return p?.height_cm && p?.weight_kg ? `${p.height_cm}/${p.weight_kg}` : '—/—'
})

async function save() {
  saving.value = true
  const patch: Record<string, unknown> = {}
  MEASURES.forEach((m) => {
    const v = form[m.key as string]
    patch[m.key as string] = v === '' || v === null || v === undefined ? null : Number(v)
  })
  SELECTS.forEach((s) => (patch[s.key as string] = form[s.key as string]))
  patch.city = form.city
  patch.body_notes = form.body_notes
  try {
    const cityChanged = patch.city !== studio.profile?.city
    await studio.saveProfile(patch as Partial<Profile>)
    if (cityChanged && typeof patch.city === 'string') studio.refreshWeather(patch.city)
  } catch (e) {
    ui.toast((e as Error).message, 'error')
  } finally {
    saving.value = false
  }
}

async function onPhoto(slot: 'full_body' | 'face_portrait', e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0]
  if (!f) return
  try {
    await studio.uploadProfilePhoto(slot, f)
    ui.toast('照片已更新', 'success')
  } catch (err) {
    ui.toast((err as Error).message, 'error')
  }
}
</script>

<template>
  <div class="profile" :class="{ mobile }">
    <section class="summary card">
      <div class="big">
        <span class="eyebrow">Body Profile</span>
        <span class="serif hl num">{{ headline }}</span>
        <span class="muted cap">身高 / 体重 · 档案完整度 <b class="num">{{ studio.analysis?.filled_score ?? 0 }}%</b></span>
      </div>
      <div class="photos">
        <label v-for="s in (['full_body', 'face_portrait'] as const)" :key="s" class="ph stone">
          <img v-if="studio.profile?.photos?.[s]" :src="`${studio.profile.photos[s]}?v=${studio.profile.updated_at}`" alt="" />
          <span v-else class="ph-empty"><Camera :size="18" :stroke-width="1.25" />{{ s === 'full_body' ? '全身照' : '面部照' }}</span>
          <input type="file" accept="image/*" @change="onPhoto(s, $event)" />
        </label>
      </div>
    </section>

    <section v-if="studio.analysis" class="analysis">
      <div v-if="Object.keys(studio.analysis.metrics).length" class="metrics">
        <div v-for="(v, k) in studio.analysis.metrics" :key="k" class="metric">
          <span class="num mv">{{ v }}</span>
          <span class="ml">{{ METRIC_LABEL[k] ?? k }}</span>
        </div>
      </div>
      <div v-if="studio.analysis.traits.length" class="chip-row">
        <span v-for="t in studio.analysis.traits" :key="t" class="badge gold">{{ t }}</span>
      </div>
      <ul class="directives">
        <li v-for="d in studio.analysis.directives" :key="d.dim">
          <span class="dim">{{ d.dim }}</span>
          <p>{{ d.rule }}</p>
        </li>
      </ul>
    </section>

    <section class="form card">
      <h3 class="h-section">围度与体态</h3>
      <div class="m-grid">
        <div v-for="m in MEASURES" :key="m.key" class="field">
          <label>{{ m.label }}</label>
          <div class="unit-wrap">
            <input v-model="form[m.key as string]" class="input num" type="number" inputmode="decimal" step="0.5" />
            <span class="unit">{{ m.unit }}</span>
          </div>
        </div>
      </div>
      <div class="s-grid">
        <div v-for="s in SELECTS" :key="s.key" class="field">
          <label>{{ s.label }}</label>
          <div class="seg">
            <button
              v-for="[v, l] in s.options"
              :key="v"
              :class="{ on: form[s.key as string] === v }"
              @click="form[s.key as string] = v"
            >
              {{ l }}
            </button>
          </div>
        </div>
      </div>
      <div class="row2">
        <div class="field">
          <label>天气城市</label>
          <input v-model="form.city" class="input" />
        </div>
        <div class="field">
          <label>体态备注</label>
          <input v-model="form.body_notes" class="input" placeholder="如：肩背厚、大腿偏壮" />
        </div>
      </div>
      <button class="btn btn-ink btn-block btn-lg" :disabled="saving" @click="save">
        <Loader2 v-if="saving" :size="15" class="spin" /><Save v-else :size="15" :stroke-width="1.5" />保存档案
      </button>
    </section>
  </div>
</template>

<style scoped>
.profile {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr);
  grid-template-areas: 'summary form' 'analysis form';
  gap: 16px;
  align-items: start;
}
.profile.mobile {
  grid-template-columns: 1fr;
  grid-template-areas: 'summary' 'analysis' 'form';
}
.summary {
  grid-area: summary;
  padding: 18px;
  display: flex;
  justify-content: space-between;
  gap: 16px;
}
.big {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.hl {
  font-size: 56px;
  line-height: 1;
  letter-spacing: -0.02em;
  font-family: var(--serif);
}
.cap {
  font-size: 12px;
}
.photos {
  display: flex;
  gap: 8px;
}
.ph {
  position: relative;
  width: 74px;
  aspect-ratio: 3 / 4;
  border-radius: var(--r-sm);
  overflow: hidden;
  cursor: pointer;
  display: grid;
  place-items: center;
}
.ph img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.ph-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  font-size: 10.5px;
  color: var(--ink-3);
}
.ph input {
  position: absolute;
  inset: 0;
  opacity: 0;
  cursor: pointer;
}
.analysis {
  grid-area: analysis;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.metrics {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(96px, 1fr));
  gap: 6px;
}
.metric {
  display: flex;
  flex-direction: column;
  padding: 10px 12px;
  border-radius: var(--r-md);
  background: var(--white);
  border: 1px solid var(--line);
}
.mv {
  font-size: 17px;
  font-weight: 500;
}
.ml {
  font-size: 10.5px;
  color: var(--ink-3);
}
.directives {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.directives li {
  padding: 12px 14px;
  border-radius: var(--r-md);
  background: var(--white);
  border-left: 2px solid var(--gold);
}
.dim {
  font-size: 12.5px;
  font-weight: 600;
}
.directives p {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--ink-2);
  line-height: 1.6;
}
.form {
  grid-area: form;
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.m-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}
.mobile .m-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
.unit-wrap {
  position: relative;
}
.unit-wrap .input {
  padding-right: 34px;
}
.unit {
  position: absolute;
  right: 10px;
  top: 50%;
  transform: translateY(-50%);
  font-size: 11px;
  color: var(--ink-4);
}
.s-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}
.mobile .s-grid {
  grid-template-columns: 1fr;
}
.seg {
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: 1fr;
  padding: 3px;
  border-radius: var(--r-sm);
  background: rgba(20, 19, 18, 0.05);
}
.seg button {
  height: 28px;
  border-radius: 7px;
  font-size: 12px;
  color: var(--ink-3);
  transition: all 0.18s;
}
.seg button.on {
  background: var(--white);
  color: var(--ink);
  box-shadow: 0 1px 3px rgba(20, 19, 18, 0.1);
}
.row2 {
  display: grid;
  grid-template-columns: 1fr 2fr;
  gap: 8px;
}
@media (max-width: 1080px) {
  .profile:not(.mobile) {
    grid-template-columns: 1fr;
    grid-template-areas: 'summary' 'analysis' 'form';
  }
}
</style>
