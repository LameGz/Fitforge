<script setup lang="ts">
import { ref } from 'vue'
import { ArrowRight, Check, ChevronLeft, Loader2, Sparkles } from 'lucide-vue-next'
import type { BuildKey, ContrastKey, StyleCard } from '@/types/v2'
import { useCriticStore } from '@/stores/critic'

const emit = defineEmits<{ done: [card: StyleCard] }>()
const critic = useCriticStore()

const step = ref<1 | 2 | 3 | 4>(1)
const build = ref<BuildKey>('inverted')
const heightCm = ref(182)
const weightKg = ref(84)
const contrast = ref<ContrastKey>('high')
const styles = ref<string[]>(['干净松弛', '轻复古工装'])
const card = ref<StyleCard | null>(null)

const BUILDS: { key: BuildKey; title: string; sub: string; hint: string }[] = [
  { key: 'inverted', title: '宽肩倒三角', sub: '肩宽厚胸 · 腰臀收束', hint: '如 182/84 健身/宽骨架' },
  { key: 'h_slim', title: '清爽偏瘦骨架', sub: '肩线偏窄 · 四肢修长', hint: '如 172/60 偏瘦体态' },
  { key: 'o_stocky', title: '复古微壮体态', sub: '上身敦实 · 腰腹略圆', hint: '如 176/78 壮实骨架' },
]

const CONTRASTS: { key: ContrastKey; title: string; desc: string; chips: string[] }[] = [
  { key: 'high', title: '高对比 · 清冷锐利', desc: '发色浓黑、眉目清晰、肤色偏白', chips: ['#141312', '#F5F3EE', '#A8CBE0'] },
  { key: 'medium', title: '中对比 · 自然温润', desc: '自然黄一/二白，五官柔和平衡', chips: ['#3F2C22', '#C2B194', '#EFECE2'] },
  { key: 'low', title: '低对比 · 柔和莫兰迪', desc: '小麦/暖调肤色，适合低饱和过渡', chips: ['#61778E', '#8E8477', '#D8D2C5'] },
]

const STYLE_TAGS = ['干净松弛', '轻复古工装', '意式老钱硬朗', '暗黑极简', '城市机能', '学院通勤']

function toggleStyle(t: string) {
  if (styles.value.includes(t)) {
    if (styles.value.length > 1) styles.value = styles.value.filter((x) => x !== t)
  } else if (styles.value.length < 3) {
    styles.value = [...styles.value, t]
  }
}

async function generate() {
  const res = await critic.submitOnboarding({
    build: build.value,
    height_cm: heightCm.value,
    weight_kg: weightKg.value,
    contrast: contrast.value,
    styles: styles.value,
  })
  card.value = res
  step.value = 4
}
</script>

<template>
  <div class="wiz">
    <div v-if="step < 4" class="prog">
      <span v-for="n in 3" :key="n" :class="{ on: step >= n }" />
    </div>

    <!-- Step 1: Build -->
    <section v-if="step === 1" class="pane">
      <span class="eyebrow">STEP 1 / 3 · 体态骨架</span>
      <h2 class="serif title">你最接近哪种肩腰轮廓？</h2>
      <div class="cards">
        <button
          v-for="b in BUILDS"
          :key="b.key"
          class="choice"
          :class="{ on: build === b.key }"
          @click="build = b.key"
        >
          <div class="c-top">
            <b>{{ b.title }}</b>
            <Check v-if="build === b.key" :size="15" :stroke-width="2" />
          </div>
          <span class="sub">{{ b.sub }}</span>
          <small class="muted">{{ b.hint }}</small>
        </button>
      </div>
      <div class="sliders">
        <label class="sl">
          <span>身高 <b class="num">{{ heightCm }} cm</b></span>
          <input v-model.number="heightCm" type="range" min="160" max="198" />
        </label>
        <label class="sl">
          <span>体重 <b class="num">{{ weightKg }} kg</b></span>
          <input v-model.number="weightKg" type="range" min="48" max="115" />
        </label>
      </div>
      <button class="btn btn-ink btn-lg btn-block" @click="step = 2">
        下一步 · 五官明暗对比 <ArrowRight :size="15" />
      </button>
    </section>

    <!-- Step 2: Contrast -->
    <section v-else-if="step === 2" class="pane">
      <span class="eyebrow">STEP 2 / 3 · 靠脸反差</span>
      <h2 class="serif title">发色、眉眼与肤色的明暗反差？</h2>
      <div class="cards">
        <button
          v-for="c in CONTRASTS"
          :key="c.key"
          class="choice"
          :class="{ on: contrast === c.key }"
          @click="contrast = c.key"
        >
          <div class="c-top">
            <b>{{ c.title }}</b>
            <div class="dots">
              <i v-for="hex in c.chips" :key="hex" :style="{ background: hex }" />
            </div>
          </div>
          <span class="sub">{{ c.desc }}</span>
        </button>
      </div>
      <div class="nav-row">
        <button class="btn btn-line" @click="step = 1"><ChevronLeft :size="15" />上一步</button>
        <button class="btn btn-ink flex1" @click="step = 3">下一步 · 风格取向 <ArrowRight :size="15" /></button>
      </div>
    </section>

    <!-- Step 3: Styles -->
    <section v-else-if="step === 3" class="pane">
      <span class="eyebrow">STEP 3 / 3 · 目标气质</span>
      <h2 class="serif title">选 1–3 个你想穿出的第一眼印象</h2>
      <div class="tags">
        <button
          v-for="t in STYLE_TAGS"
          :key="t"
          class="tag-btn"
          :class="{ on: styles.includes(t) }"
          @click="toggleStyle(t)"
        >
          {{ t }}
        </button>
      </div>
      <div class="nav-row">
        <button class="btn btn-line" @click="step = 2"><ChevronLeft :size="15" />上一步</button>
        <button class="btn btn-gold flex1" :disabled="critic.onboardingLoading" @click="generate">
          <Loader2 v-if="critic.onboardingLoading" :size="15" class="spin" />
          <Sparkles v-else :size="15" />生成我的个人风格卡
        </button>
      </div>
    </section>

    <!-- Step 4: Generated Shareable Style Card -->
    <section v-else-if="card" class="pane result">
      <div class="style-card">
        <span class="eyebrow">FITFORGE · PERSONAL STYLE CARD</span>
        <h2 class="serif sc-title">{{ card.style_title }}</h2>
        <p v-if="card.subtitle" class="muted sc-sub">{{ card.subtitle }}</p>

        <div class="pal">
          <div v-for="(sw, i) in card.palette" :key="i" class="sw">
            <span class="sw-dot" :style="{ background: sw.hex }" />
            <small>{{ sw.name }}</small>
          </div>
        </div>

        <div class="block">
          <span class="eyebrow">黄金公式</span>
          <ul>
            <li v-for="(f, i) in card.formulas" :key="i">{{ f }}</li>
          </ul>
        </div>

        <div class="dd-grid">
          <div class="dd ok">
            <b>必守要点</b>
            <ul>
              <li v-for="(d, i) in card.dos" :key="i">{{ d }}</li>
            </ul>
          </div>
          <div class="dd warn">
            <b>避坑红线</b>
            <ul>
              <li v-for="(d, i) in card.donts" :key="i">{{ d }}</li>
            </ul>
          </div>
        </div>
      </div>

      <button class="btn btn-ink btn-lg btn-block" @click="emit('done', card)">
        进入该体型 10 秒视觉验收体验 <ArrowRight :size="15" />
      </button>
      <button class="btn btn-ghost btn-sm" @click="step = 1">重新测一次</button>
    </section>
  </div>
</template>

<style scoped>
.wiz {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.prog {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px;
}
.prog span {
  height: 3px;
  border-radius: 99px;
  background: var(--line-2);
}
.prog span.on {
  background: var(--cocoa);
}
.pane {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.title {
  margin: 0;
  font-size: 26px;
  line-height: 1.15;
}
.cards {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.choice {
  padding: 13px 14px;
  border-radius: var(--r-md);
  border: 1px solid var(--line-2);
  background: var(--white);
  text-align: left;
  display: flex;
  flex-direction: column;
  gap: 3px;
  transition: all 0.16s var(--ease);
}
.choice.on {
  border-color: var(--ink);
  background: #faf7f0;
  box-shadow: 0 0 0 1px var(--ink) inset;
}
.c-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 14px;
}
.sub {
  font-size: 12.5px;
  color: var(--ink-2);
}
.dots {
  display: flex;
  gap: 4px;
}
.dots i {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  box-shadow: 0 0 0 1px rgba(20, 19, 18, 0.15);
}
.sliders {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  padding: 12px;
  border-radius: var(--r-md);
  background: var(--white);
  border: 1px solid var(--line);
}
.sl {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 12px;
  color: var(--ink-3);
}
.sl b {
  color: var(--ink);
}
.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.tag-btn {
  padding: 10px 16px;
  border-radius: 999px;
  border: 1px solid var(--line-2);
  background: var(--white);
  font-size: 13px;
  color: var(--ink-2);
}
.tag-btn.on {
  background: var(--ink);
  border-color: var(--ink);
  color: var(--paper);
}
.nav-row {
  display: flex;
  gap: 8px;
}
.flex1 {
  flex: 1;
}
.style-card {
  padding: 18px;
  border-radius: var(--r-lg);
  background: var(--white);
  border: 1px solid var(--line-2);
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.sc-title {
  margin: 0;
  font-size: 26px;
  line-height: 1.15;
}
.sc-sub {
  margin: 0;
  font-size: 12px;
}
.pal {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}
.sw {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: var(--ink-3);
}
.sw-dot {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  box-shadow: 0 0 0 1px rgba(20, 19, 18, 0.14);
}
.block ul,
.dd ul {
  margin: 6px 0 0;
  padding-left: 16px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--ink-2);
}
.dd-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}
.dd {
  padding: 10px;
  border-radius: var(--r-sm);
  font-size: 11.5px;
}
.dd.ok {
  background: var(--ok-soft);
}
.dd.warn {
  background: var(--warn-soft);
}
</style>
