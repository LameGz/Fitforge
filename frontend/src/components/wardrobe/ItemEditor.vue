<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { LayoutGrid, ScanEye, Scissors, Trash2, Save, Loader2, Sparkles } from 'lucide-vue-next'
import type { Item } from '@/types'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'
import { FIT_OPTIONS, GROUP_OPTIONS, ROLE_OPTIONS, cutoutOf } from '@/utils/catalog'

const props = defineProps<{ item: Item }>()
const emit = defineEmits<{ done: []; toCanvas: [] }>()
const studio = useStudioStore()
const ui = useUiStore()

const form = reactive({ name: '', group: '', layer_role: '', fit: '', size_label: '', notes: '' })
const busy = ref<'' | 'save' | 'vlm' | 'recut' | 'delete'>('')
const isWish = computed(() => !!props.item.is_wishlist)

watch(
  () => props.item,
  (it) => {
    form.name = it.name
    form.group = String(it.category?.group ?? 'top')
    form.layer_role = String(it.styling?.layer_role ?? form.group)
    form.fit = String(it.construction?.fit ?? 'regular')
    form.size_label = it.personal_fit?.size_label ?? ''
    form.notes = it.personal_fit?.notes ?? ''
  },
  { immediate: true },
)

const facts = computed(() => {
  const it = props.item
  const out: [string, string][] = []
  if (it.category?.type) out.push(['品类', `${it.category.type}${it.category.subtype ? ` · ${it.category.subtype}` : ''}`])
  if (it.fabric?.visual_material?.length) out.push(['材质', it.fabric.visual_material.join(' / ')])
  if (typeof it.fabric?.structure === 'number') out.push(['挺括度', it.fabric.structure.toFixed(2)])
  if (typeof it.fabric?.thermal_level === 'number') out.push(['保暖', `L${it.fabric.thermal_level}`])
  if (typeof it.styling?.formality === 'number') out.push(['正式度', it.styling.formality.toFixed(2)])
  return out
})

async function run<T>(kind: typeof busy.value, fn: () => Promise<T>, ok: string) {
  busy.value = kind
  try {
    await fn()
    ui.toast(ok, 'success')
  } catch (e) {
    ui.toast((e as Error).message, 'error')
  } finally {
    busy.value = ''
  }
}

const save = () =>
  run(
    'save',
    () =>
      studio.patchItem(props.item.id, {
        name: form.name.trim() || props.item.name,
        category: { ...props.item.category, group: form.group },
        styling: { layer_role: form.layer_role },
        construction: { fit: form.fit },
        personal_fit: { size_label: form.size_label, notes: form.notes },
      }),
    '已保存',
  )
const vlm = () => run('vlm', () => studio.analyze(props.item.id), '国模识图完成，属性已更新')
const recut = (mode: string) => run('recut', () => studio.recut(props.item.id, mode), '已重新抠图')
async function remove() {
  if (!confirm(`从衣橱删除「${props.item.name}」？`)) return
  await run('delete', () => studio.deleteItem(props.item.id), '已删除')
  emit('done')
}
function toCanvas() {
  studio.addToCanvas(props.item.id)
  emit('toCanvas')
}
async function promote() {
  try {
    await studio.promote(props.item.id)
    emit('done')
  } catch (e) {
    ui.toast((e as Error).message, 'error')
  }
}
</script>

<template>
  <div class="editor">
    <div class="hero stone">
      <img class="garment" :src="cutoutOf(item)" :alt="item.name" />
      <div class="palette">
        <span
          v-for="(c, i) in item.appearance?.palette ?? []"
          :key="i"
          class="sw"
          :style="{ background: c.hex }"
          :title="`${c.name} ${c.hex}`"
        />
      </div>
      <span v-if="item.provenance?.needs_review" class="badge gold review">待确认</span>
    </div>

    <div v-if="isWish && item.wishlist_meta" class="wish-meta">
      <span class="badge ink">{{ item.wishlist_meta.priority }}</span>
      <p>{{ item.wishlist_meta.unlocks_reason }}</p>
    </div>

    <div class="facts">
      <div v-for="[k, v] in facts" :key="k" class="fact">
        <span class="k">{{ k }}</span><span class="v num">{{ v }}</span>
      </div>
    </div>

    <template v-if="!isWish">
      <div class="field">
        <label>名称</label>
        <input v-model="form.name" class="input" />
      </div>
      <div class="row3">
        <div class="field">
          <label>大类</label>
          <select v-model="form.group" class="select">
            <option v-for="g in GROUP_OPTIONS" :key="g.value" :value="g.value">{{ g.label }}</option>
          </select>
        </div>
        <div class="field">
          <label>层位</label>
          <select v-model="form.layer_role" class="select">
            <option v-for="r in ROLE_OPTIONS" :key="r.value" :value="r.value">{{ r.label }}</option>
          </select>
        </div>
        <div class="field">
          <label>版型</label>
          <select v-model="form.fit" class="select">
            <option v-for="f in FIT_OPTIONS" :key="f.value" :value="f.value">{{ f.label }}</option>
          </select>
        </div>
      </div>
      <div class="row2">
        <div class="field">
          <label>尺码</label>
          <input v-model="form.size_label" class="input num" placeholder="如 XL / 50 / 32" />
        </div>
        <div class="field">
          <label>试穿备注</label>
          <input v-model="form.notes" class="input" placeholder="肩线合适、裤长略长…" />
        </div>
      </div>
    </template>

    <div class="actions">
      <button class="btn btn-ink" @click="toCanvas"><LayoutGrid :size="14" :stroke-width="1.5" />上画布</button>
      <template v-if="!isWish">
        <button class="btn btn-line" :disabled="!!busy" @click="save">
          <Loader2 v-if="busy === 'save'" :size="14" class="spin" /><Save v-else :size="14" :stroke-width="1.5" />保存
        </button>
        <button class="btn btn-line" :disabled="!!busy" @click="vlm">
          <Loader2 v-if="busy === 'vlm'" :size="14" class="spin" /><ScanEye v-else :size="14" :stroke-width="1.5" />国模识图
        </button>
        <button class="btn btn-ghost" :disabled="!!busy" @click="recut('rembg')">
          <Loader2 v-if="busy === 'recut'" :size="14" class="spin" /><Scissors v-else :size="14" :stroke-width="1.5" />重新抠图
        </button>
        <button class="btn btn-ghost danger" :disabled="!!busy" @click="remove"><Trash2 :size="14" :stroke-width="1.5" />删除</button>
      </template>
      <button v-else class="btn btn-gold" @click="promote"><Sparkles :size="14" :stroke-width="1.5" />已购入库</button>
    </div>
  </div>
</template>

<style scoped>
.editor {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.hero {
  position: relative;
  aspect-ratio: 4 / 3;
  border-radius: var(--r-lg);
  display: grid;
  place-items: center;
  overflow: hidden;
}
.hero img {
  max-width: 70%;
  max-height: 82%;
  object-fit: contain;
}
.palette {
  position: absolute;
  left: 12px;
  bottom: 12px;
  display: flex;
  gap: 4px;
}
.sw {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  box-shadow: 0 0 0 2px #fff, 0 0 0 3px rgba(20, 19, 18, 0.08);
}
.review {
  position: absolute;
  top: 12px;
  right: 12px;
}
.wish-meta {
  display: flex;
  gap: 10px;
  align-items: flex-start;
}
.wish-meta p {
  margin: 0;
  font-size: 12.5px;
  color: var(--ink-2);
}
.facts {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(140px, 1fr));
  gap: 6px;
}
.fact {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  padding: 7px 10px;
  border-radius: var(--r-sm);
  background: var(--white);
  border: 1px solid var(--line);
  font-size: 11.5px;
}
.fact .k {
  color: var(--ink-3);
  flex: none;
}
.fact .v {
  text-align: right;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.row3 {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}
.row2 {
  display: grid;
  grid-template-columns: 1fr 1.6fr;
  gap: 8px;
}
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.danger {
  color: var(--warn);
}
</style>
