<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Award, CalendarDays, CheckCircle2, Flame, Loader2, Shirt, Star, WashingMachine } from 'lucide-vue-next'
import { useDailyStore } from '@/stores/daily'
import { useStudioStore } from '@/stores/studio'

const props = withDefaults(defineProps<{ compact?: boolean }>(), { compact: false })
const emit = defineEmits<{ loadedFormula: [] }>()

const daily = useDailyStore()
const studio = useStudioStore()

const rating = ref(5)
const wouldRepeat = ref(true)
const notes = ref('')
const selectedDate = ref('')

onMounted(() => {
  daily.loadCalendar()
  daily.loadFormulas()
})

const daysInMonth = computed(() => {
  const [y, m] = daily.month.split('-').map(Number)
  const total = new Date(y, m, 0).getDate()
  const firstDow = new Date(y, m - 1, 1).getDay()
  const byDate = new Map(daily.calendar.events.map((e) => [e.date, e]))
  const cells: { day: number | null; date: string; event: (typeof daily.calendar.events)[number] | null }[] = []
  for (let i = 0; i < firstDow; i++) cells.push({ day: null, date: '', event: null })
  for (let d = 1; d <= total; d++) {
    const key = `${daily.month}-${String(d).padStart(2, '0')}`
    cells.push({ day: d, date: key, event: byDate.get(key) ?? null })
  }
  return cells
})

const selectedEvent = computed(() => daily.calendar.events.find((e) => e.date === selectedDate.value) ?? null)

async function submitCheckin() {
  const ids = studio.placed.map((p) => p.item_id)
  const ok = await daily.checkin({
    title: studio.lookTitle || '今日实穿打卡',
    item_ids: ids,
    weather: studio.weather,
    occasion: studio.occasion,
    rating: rating.value,
    would_repeat: wouldRepeat.value,
    notes: notes.value.trim() || undefined,
  })
  if (ok) notes.value = ''
}

async function loadFormulaToCanvas(ids: string[], title: string) {
  await studio.loadIds(ids, title)
  emit('loadedFormula')
}
</script>

<template>
  <div class="daily" :class="{ compact: props.compact }">
    <!-- ── Today Check-In ── -->
    <section class="card box">
      <div class="row-head">
        <div>
          <span class="eyebrow">DAILY CHECK-IN</span>
          <h3 class="h-section">今日实穿打卡</h3>
        </div>
        <span class="badge gold"><Flame :size="11" /> 连续 {{ daily.calendar.streak_days }} 天</span>
      </div>
      <p class="muted sub">
        当前画布 <b>{{ studio.placed.length }}</b> 件单品。打卡后自动累加穿着次数、提醒换洗，穿满 3 次晋升「招牌公式」。
      </p>
      <div class="stars">
        <span class="muted">满意度</span>
        <button v-for="n in 5" :key="n" class="star" :class="{ on: n <= rating }" @click="rating = n">
          <Star :size="16" :fill="n <= rating ? 'currentColor' : 'none'" :stroke-width="1.6" />
        </button>
        <label class="chk">
          <input v-model="wouldRepeat" type="checkbox" />
          愿意复穿
        </label>
      </div>
      <input v-model="notes" class="input" placeholder="一句话记录体感（如：10°C 刚合适 / 领口露白很提气）" />
      <button class="btn btn-ink btn-block" :disabled="daily.checkingIn || !studio.placed.length" @click="submitCheckin">
        <Loader2 v-if="daily.checkingIn" :size="14" class="spin" />
        <CheckCircle2 v-else :size="14" />
        记录今日已穿（{{ studio.placed.length }} 件）
      </button>
    </section>

    <!-- ── Monthly Calendar ── -->
    <section class="card box">
      <div class="row-head">
        <span class="eyebrow"><CalendarDays :size="11" /> 穿搭日历 · {{ daily.month }}</span>
        <span class="num muted">{{ daily.calendar.events.length }} 次记录</span>
      </div>
      <div class="dow">
        <span v-for="d in ['日', '一', '二', '三', '四', '五', '六']" :key="d">{{ d }}</span>
      </div>
      <div class="cal-grid">
        <button
          v-for="(c, idx) in daysInMonth"
          :key="idx"
          class="cal-cell"
          :class="{ empty: !c.day, worn: !!c.event, on: selectedDate === c.date && !!c.date }"
          :disabled="!c.event"
          @click="selectedDate = c.date"
        >
          <span v-if="c.day" class="num">{{ c.day }}</span>
          <i v-if="c.event" class="cal-dot" />
        </button>
      </div>
      <div v-if="selectedEvent" class="ev-card">
        <div class="row-head">
          <b>{{ selectedEvent.date }} · {{ selectedEvent.title || '实穿记录' }}</b>
          <span class="badge gold">{{ selectedEvent.rating }}★</span>
        </div>
        <p v-if="selectedEvent.notes" class="muted sub">{{ selectedEvent.notes }}</p>
        <button
          class="btn btn-line btn-sm"
          @click="loadFormulaToCanvas(selectedEvent.item_ids, selectedEvent.title || '历史穿搭')"
        >
          <Shirt :size="13" />重新载入画布
        </button>
      </div>
    </section>

    <!-- ── Laundry Basket ── -->
    <section class="card box">
      <div class="row-head">
        <span class="eyebrow"><WashingMachine :size="11" /> 脏衣篮与换洗提醒</span>
        <span class="badge" :class="daily.laundryCount ? 'warn' : 'ok'">{{ daily.laundryCount }} 件</span>
      </div>
      <div v-if="daily.calendar.laundry_items.length" class="list">
        <div v-for="l in daily.calendar.laundry_items" :key="l.item_id" class="list-row">
          <div>
            <b>{{ l.name || studio.itemById(l.item_id)?.name || l.item_id }}</b>
            <small class="muted">
              {{ l.status === 'laundry' ? '正在清洗' : '达到换洗阈值' }}
              <template v-if="l.wears_since_wash !== undefined"> · 已穿 {{ l.wears_since_wash }} 次</template>
            </small>
          </div>
          <button class="btn btn-line btn-sm" @click="daily.setLaundry(l.item_id, false)">已洗归位</button>
        </div>
      </div>
      <p v-else class="muted sub">衣橱全部清爽在线，暂无待洗单品。</p>
    </section>

    <!-- ── Signature Formulas ── -->
    <section class="card box">
      <div class="row-head">
        <span class="eyebrow"><Award :size="11" /> 招牌公式 · 3 次复穿晋升</span>
        <span class="num muted">{{ daily.promotedFormulas.length }} 套已晋升</span>
      </div>
      <div v-if="daily.formulas.length" class="list">
        <div v-for="f in daily.formulas" :key="f.formula_id" class="list-row">
          <div class="f-info">
            <div class="f-head">
              <span class="badge" :class="f.promoted ? 'ok' : 'gold'">
                {{ f.promoted ? '招牌公式' : `${f.wears}/${f.required}` }}
              </span>
              <b>{{ f.title }}</b>
            </div>
            <div class="f-prog">
              <span :style="{ width: `${Math.min(100, (f.wears / Math.max(1, f.required)) * 100)}%` }" />
            </div>
          </div>
          <button class="btn btn-ghost btn-sm" @click="loadFormulaToCanvas(f.item_ids, f.title)">上画布</button>
        </div>
      </div>
      <p v-else class="muted sub">持续打卡喜欢的搭配，满 3 个独立日高分实穿即自动晋升为你的招牌公式。</p>
    </section>
  </div>
</template>

<style scoped>
.daily {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.box {
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.row-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.sub {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
}
.stars {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
}
.star {
  color: var(--ink-4);
}
.star.on {
  color: var(--gold);
}
.chk {
  margin-left: auto;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--ink-2);
}
.dow,
.cal-grid {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 4px;
  text-align: center;
}
.dow span {
  font-size: 10.5px;
  color: var(--ink-4);
}
.cal-cell {
  height: 32px;
  border-radius: 8px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  font-size: 11.5px;
  color: var(--ink-3);
  position: relative;
}
.cal-cell.worn {
  background: var(--gold-soft);
  color: var(--ink);
  font-weight: 600;
}
.cal-cell.on {
  background: var(--ink);
  color: var(--paper);
}
.cal-dot {
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: var(--cocoa);
  margin-top: 1px;
}
.cal-cell.on .cal-dot {
  background: var(--paper);
}
.ev-card {
  padding: 10px;
  border-radius: var(--r-sm);
  background: var(--paper);
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 12px;
}
.list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.list-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 10px;
  border-radius: var(--r-sm);
  background: var(--paper);
  font-size: 12px;
}
.list-row b {
  display: block;
}
.f-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.f-head {
  display: flex;
  align-items: center;
  gap: 6px;
}
.f-prog {
  height: 4px;
  border-radius: 99px;
  background: rgba(20, 19, 18, 0.08);
  overflow: hidden;
}
.f-prog span {
  display: block;
  height: 100%;
  background: var(--ok);
}
</style>
