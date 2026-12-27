<script setup lang="ts">
import { computed } from 'vue'
import { Loader2, Ruler, KeyRound, ShieldAlert, Sparkles } from 'lucide-vue-next'
import ScoreBars from '@/components/common/ScoreBars.vue'
import { useStudioStore } from '@/stores/studio'

defineProps<{ compact?: boolean }>()
const studio = useStudioStore()

const ev = computed(() => studio.evaluation)
const findings = computed(() => {
  const order: Record<string, number> = { warn: 0, tip: 1, pass: 2 }
  return [...(ev.value?.findings ?? [])].sort((a, b) => (order[a.status] ?? 3) - (order[b.status] ?? 3))
})
const warnCount = computed(() => findings.value.filter((f) => f.status === 'warn').length)

/** Wishlist items currently on canvas, enriched with full wishlist meta */
const wishCards = computed(() =>
  studio.placedWishItems.map((item) => {
    const delta = ev.value?.wishlist_delta?.wishlist_items.find((w) => w.id === item.id)
    return {
      item,
      priority: delta?.priority ?? item.wishlist_meta?.priority,
      specs: delta?.target_specs?.length ? delta.target_specs : item.wishlist_meta?.target_specs ?? [],
      reason: delta?.unlocks_reason || item.wishlist_meta?.unlocks_reason || '',
      pitfalls: item.wishlist_meta?.avoid_pitfalls ?? [],
    }
  }),
)
const STATUS_LABEL: Record<string, string> = { pass: '成立', tip: '建议', warn: '需调整' }
</script>

<template>
  <div class="diag" :class="{ compact }">
    <div v-if="!ev && !studio.evaluating" class="empty">
      <Sparkles :size="22" :stroke-width="1" />
      <p class="serif lead">Awaiting a look</p>
      <p>放上单品后，规则引擎会实时给出三维评分与穿法诊断。</p>
    </div>

    <template v-else>
      <section class="hero">
        <div class="score-wrap">
          <span class="serif score">{{ ev ? Math.round(ev.score) : '··' }}</span>
          <Loader2 v-if="studio.evaluating" :size="14" :stroke-width="1.5" class="spin ld" />
        </div>
        <div class="hero-txt">
          <span class="eyebrow">Rule Score · v{{ ev?.version ?? '—' }}</span>
          <p class="summary">{{ ev?.summary }}</p>
          <span v-if="ev?.weather_tier" class="badge gold">{{ ev.weather_tier.label }} · {{ ev.weather_tier.temp_c }}°</span>
        </div>
      </section>

      <ScoreBars :scores="ev?.scores" :compact="compact" />

      <section v-if="wishCards.length" class="block">
        <h4 class="eyebrow">虚拟待购推演</h4>
        <article v-for="w in wishCards" :key="w.item.id" class="wish">
          <header>
            <span class="badge ink">{{ w.priority || '待购' }}</span>
            <span class="w-name">{{ w.item.name }}</span>
          </header>
          <div v-if="w.specs.length" class="specs">
            <span v-for="s in w.specs" :key="s" class="spec num"><Ruler :size="10" :stroke-width="1.5" />{{ s }}</span>
          </div>
          <p v-if="w.reason" class="reason"><KeyRound :size="11" :stroke-width="1.5" />{{ w.reason }}</p>
          <p v-if="w.pitfalls.length" class="pitfall"><ShieldAlert :size="11" :stroke-width="1.5" />{{ w.pitfalls.join(' · ') }}</p>
        </article>
      </section>

      <section v-if="ev?.styling_notes?.length" class="block">
        <h4 class="eyebrow">穿法细节</h4>
        <ol class="notes">
          <li v-for="(n, i) in ev.styling_notes" :key="i"><span class="num idx">{{ String(i + 1).padStart(2, '0') }}</span>{{ n }}</li>
        </ol>
      </section>

      <section v-if="findings.length" class="block">
        <h4 class="eyebrow">
          规则诊断
          <span v-if="warnCount" class="badge warn">{{ warnCount }} 处调整</span>
        </h4>
        <ul class="findings">
          <li v-for="f in findings" :key="f.rule_id + f.title" :class="f.status">
            <div class="f-head">
              <span class="num rid">{{ f.rule_id }}</span>
              <span class="f-title">{{ f.title }}</span>
              <span class="f-st">{{ STATUS_LABEL[f.status] ?? f.status }}</span>
            </div>
            <p class="f-detail">{{ f.detail }}</p>
            <p v-if="f.action" class="f-action">→ {{ f.action }}</p>
          </li>
        </ul>
      </section>
    </template>
  </div>
</template>

<style scoped>
.diag {
  display: flex;
  flex-direction: column;
  gap: 20px;
}
.diag.compact {
  gap: 16px;
}
.empty .lead {
  font-size: 21px;
  font-style: italic;
  color: var(--ink-2);
  margin: 4px 0 0;
}
.empty p {
  margin: 0;
  max-width: 240px;
}
.hero {
  display: flex;
  align-items: flex-start;
  gap: 16px;
}
.score-wrap {
  position: relative;
  flex: none;
}
.score {
  display: block;
  font-size: 68px;
  line-height: 0.86;
  font-weight: 500;
  letter-spacing: -0.02em;
  font-variant-numeric: lining-nums tabular-nums;
}
.compact .score {
  font-size: 56px;
}
.ld {
  position: absolute;
  top: 0;
  right: -16px;
  color: var(--ink-3);
}
.hero-txt {
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
  padding-top: 2px;
}
.summary {
  margin: 0;
  font-size: 13px;
  color: var(--ink-2);
  line-height: 1.5;
}
.hero-txt .badge {
  align-self: flex-start;
}
.block {
  display: flex;
  flex-direction: column;
  gap: 9px;
}
.block h4 {
  margin: 0;
  display: flex;
  align-items: center;
  gap: 8px;
}
.wish {
  padding: 12px;
  border-radius: var(--r-md);
  background: linear-gradient(180deg, #fff 0%, #fbf8f3 100%);
  border: 1px solid rgba(155, 119, 72, 0.28);
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.wish header {
  display: flex;
  align-items: center;
  gap: 8px;
}
.w-name {
  font-size: 13px;
  font-weight: 600;
}
.specs {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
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
.reason,
.pitfall {
  margin: 0;
  display: flex;
  gap: 6px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--ink-2);
}
.reason svg,
.pitfall svg {
  flex: none;
  margin-top: 4px;
  color: var(--gold);
}
.pitfall {
  color: var(--warn);
}
.pitfall svg {
  color: var(--warn);
}
.notes {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 7px;
}
.notes li {
  display: flex;
  gap: 10px;
  font-size: 12.5px;
  line-height: 1.55;
  color: var(--ink-2);
}
.idx {
  flex: none;
  font-size: 10.5px;
  color: var(--gold);
  padding-top: 2px;
}
.findings {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.findings li {
  position: relative;
  padding: 8px 0 8px 14px;
  border-bottom: 1px solid var(--line);
}
.findings li:last-child {
  border-bottom: 0;
}
.findings li::before {
  content: '';
  position: absolute;
  left: 0;
  top: 11px;
  bottom: 11px;
  width: 2px;
  border-radius: 2px;
  background: var(--ok);
}
.findings li.tip::before {
  background: var(--tip);
}
.findings li.warn::before {
  background: var(--warn);
}
.f-head {
  display: flex;
  align-items: baseline;
  gap: 8px;
}
.rid {
  font-size: 10px;
  color: var(--ink-4);
}
.f-title {
  flex: 1;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink);
}
.f-st {
  font-size: 10.5px;
  color: var(--ok);
}
.tip .f-st {
  color: var(--tip);
}
.warn .f-st {
  color: var(--warn);
}
.f-detail {
  margin: 3px 0 0;
  font-size: 12px;
  line-height: 1.55;
  color: var(--ink-3);
}
.f-action {
  margin: 3px 0 0;
  font-size: 12px;
  color: var(--ink-2);
}
</style>
