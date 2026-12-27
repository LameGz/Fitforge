<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref } from 'vue'
import { Camera, Images, Loader2, Upload, X } from 'lucide-vue-next'
import ToggleSwitch from '@/components/common/ToggleSwitch.vue'
import { useStudioStore } from '@/stores/studio'
import { useLlmStore } from '@/stores/llm'
import { useUiStore } from '@/stores/ui'
import type { UploadOptions } from '@/types'
import { FIT_OPTIONS, GROUP_OPTIONS } from '@/utils/catalog'

const props = defineProps<{ mobile?: boolean }>()
const emit = defineEmits<{ done: [count: number] }>()

const studio = useStudioStore()
const llm = useLlmStore()
const ui = useUiStore()
const files = ref<{ file: File; url: string }[]>([])
const uploading = ref(false)
const dragOver = ref(false)
const opts = reactive<UploadOptions>({
  group: 'top',
  layer_role: 'top',
  fit: 'regular',
  cutout_mode: 'auto',
  auto_tag_with_vlm: false,
})
opts.auto_tag_with_vlm = Boolean(studio.health?.llm_ready?.vision || llm.ready.vision)

const visionReady = computed(() => Boolean(studio.health?.llm_ready?.vision || llm.ready.vision))

function pickGroup(v: string) {
  const g = GROUP_OPTIONS.find((x) => x.value === v)
  if (!g) return
  opts.group = g.value
  opts.layer_role = g.role
}

function addFiles(list: FileList | null) {
  if (!list) return
  Array.from(list)
    .filter((f) => f.type.startsWith('image/') || /\.(heic|heif)$/i.test(f.name))
    .forEach((f) => files.value.push({ file: f, url: URL.createObjectURL(f) }))
}
function removeAt(i: number) {
  URL.revokeObjectURL(files.value[i].url)
  files.value.splice(i, 1)
}
function onDrop(e: DragEvent) {
  dragOver.value = false
  addFiles(e.dataTransfer?.files ?? null)
}
onBeforeUnmount(() => files.value.forEach((f) => URL.revokeObjectURL(f.url)))

async function submit() {
  if (!files.value.length) return
  uploading.value = true
  try {
    const created = await studio.upload(
      files.value.map((f) => f.file),
      { ...opts },
    )
    ui.toast(`已入库 ${created.length} 件${opts.auto_tag_with_vlm ? ' · 国模识图完成' : ''}`, 'success')
    files.value.forEach((f) => URL.revokeObjectURL(f.url))
    files.value = []
    emit('done', created.length)
  } catch (e) {
    ui.toast((e as Error).message, 'error')
  } finally {
    uploading.value = false
  }
}
</script>

<template>
  <div class="upload">
    <div v-if="props.mobile" class="capture-row">
      <label class="cap-btn">
        <Camera :size="22" :stroke-width="1.25" />
        <span>拍照</span>
        <input type="file" accept="image/*" capture="environment" @change="addFiles(($event.target as HTMLInputElement).files)" />
      </label>
      <label class="cap-btn">
        <Images :size="22" :stroke-width="1.25" />
        <span>相册多选</span>
        <input type="file" accept="image/*" multiple @change="addFiles(($event.target as HTMLInputElement).files)" />
      </label>
    </div>
    <label
      v-else
      class="drop stone"
      :class="{ over: dragOver }"
      @dragover.prevent="dragOver = true"
      @dragleave="dragOver = false"
      @drop.prevent="onDrop"
    >
      <Upload :size="22" :stroke-width="1.25" />
      <span class="serif d-t">Drop garments here</span>
      <span class="d-s">拖入或点击选择多张平铺照，自动抠图 + Lab 测色</span>
      <input type="file" accept="image/*" multiple @change="addFiles(($event.target as HTMLInputElement).files)" />
    </label>

    <div v-if="files.length" class="previews">
      <div v-for="(f, i) in files" :key="f.url" class="pv">
        <img :src="f.url" alt="" />
        <button class="x" aria-label="移除" @click="removeAt(i)"><X :size="11" :stroke-width="2" /></button>
      </div>
    </div>

    <div class="field">
      <span class="field-label">大类</span>
      <div class="chip-row">
        <button v-for="g in GROUP_OPTIONS" :key="g.value" class="chip" :class="{ on: opts.group === g.value }" @click="pickGroup(g.value)">
          {{ g.label }}
        </button>
      </div>
    </div>
    <div class="row2">
      <div class="field">
        <span class="field-label">版型</span>
        <select v-model="opts.fit" class="select">
          <option v-for="f in FIT_OPTIONS" :key="f.value" :value="f.value">{{ f.label }}</option>
        </select>
      </div>
      <div class="field">
        <span class="field-label">抠图</span>
        <select v-model="opts.cutout_mode" class="select">
          <option value="auto">自动</option>
          <option value="rembg">AI 精抠 (rembg)</option>
          <option value="border">纯色背景</option>
          <option value="none">不抠图</option>
        </select>
      </div>
    </div>
    <div class="vlm-box">
      <ToggleSwitch
        v-model="opts.auto_tag_with_vlm"
        label="入库后自动调用国模视觉识图"
        :hint="visionReady ? '识别品类、版型、材质与场合，自动填好属性' : '未配置识图国模，开启后将由后端尝试调用'"
      />
    </div>

    <button class="btn btn-ink btn-lg btn-block" :disabled="!files.length || uploading" @click="submit">
      <Loader2 v-if="uploading" :size="16" class="spin" />
      <Upload v-else :size="16" :stroke-width="1.5" />
      {{ uploading ? '处理中…' : files.length ? `入库 ${files.length} 件` : '先选择照片' }}
    </button>
  </div>
</template>

<style scoped>
.upload {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.capture-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}
.cap-btn,
.drop {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  cursor: pointer;
  color: var(--ink-2);
}
.cap-btn {
  height: 96px;
  border-radius: var(--r-lg);
  background: var(--white);
  border: 1px solid var(--line);
  font-size: 13px;
  transition: transform 0.15s var(--ease);
}
.cap-btn:active {
  transform: scale(0.97);
}
.cap-btn input,
.drop input {
  position: absolute;
  inset: 0;
  opacity: 0;
  cursor: pointer;
}
.drop {
  height: 150px;
  border-radius: var(--r-lg);
  border: 1px dashed var(--line-2);
  transition: border-color 0.2s;
}
.drop.over {
  border-color: var(--ink);
}
.d-t {
  font-size: 20px;
  font-style: italic;
  color: var(--ink);
}
.d-s {
  font-size: 12px;
  color: var(--ink-3);
}
.previews {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(64px, 1fr));
  gap: 6px;
}
.pv {
  position: relative;
  aspect-ratio: 1;
  border-radius: var(--r-sm);
  overflow: hidden;
  background: var(--stone);
}
.pv img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.pv .x {
  position: absolute;
  top: 3px;
  right: 3px;
  display: grid;
  place-items: center;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: rgba(20, 19, 18, 0.7);
  color: #fff;
}
.row2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}
.vlm-box {
  padding: 10px 12px;
  border-radius: var(--r-md);
  background: var(--white);
  border: 1px solid var(--line);
}
</style>
