<script setup lang="ts">
import { ref } from 'vue'
import {
  ZoomIn,
  ZoomOut,
  RotateCcw,
  RotateCw,
  BringToFront,
  SendToBack,
  Crown,
  Trash2,
  LayoutTemplate,
  Eraser,
  BookmarkPlus,
  Download,
  Loader2,
} from 'lucide-vue-next'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'
import { downloadPoster } from '@/utils/poster'

const studio = useStudioStore()
const ui = useUiStore()
const exporting = ref(false)

async function exportPng() {
  if (!studio.placed.length) return ui.toast('画布还是空的', 'error')
  exporting.value = true
  try {
    await downloadPoster({
      placements: studio.placed,
      itemById: studio.itemById,
      title: studio.lookTitle || 'Today’s Look',
      subtitle: studio.evaluation?.summary,
      colors: studio.evaluation?.color_breakdown,
      score: studio.evaluation?.score ?? null,
    })
    ui.toast('已导出 1080×1440 杂志画报', 'success')
  } catch (e) {
    ui.toast((e as Error).message, 'error')
  } finally {
    exporting.value = false
  }
}

defineExpose({ exportPng })
</script>

<template>
  <div class="toolbar">
    <div class="grp" :class="{ dim: !studio.selected }">
      <button class="icon-btn" title="缩小 (-)" :disabled="!studio.selected" @click="studio.nudgeSelected({ scale: 0.92 })">
        <ZoomOut :size="16" :stroke-width="1.5" />
      </button>
      <button class="icon-btn" title="放大 (+)" :disabled="!studio.selected" @click="studio.nudgeSelected({ scale: 1.08 })">
        <ZoomIn :size="16" :stroke-width="1.5" />
      </button>
      <button class="icon-btn" title="左旋 ([)" :disabled="!studio.selected" @click="studio.nudgeSelected({ rotation: -4 })">
        <RotateCcw :size="16" :stroke-width="1.5" />
      </button>
      <button class="icon-btn" title="右旋 (])" :disabled="!studio.selected" @click="studio.nudgeSelected({ rotation: 4 })">
        <RotateCw :size="16" :stroke-width="1.5" />
      </button>
      <span class="sep" />
      <button class="icon-btn" title="置顶" :disabled="!studio.selected" @click="studio.bringToFront()">
        <BringToFront :size="16" :stroke-width="1.5" />
      </button>
      <button class="icon-btn" title="置底" :disabled="!studio.selected" @click="studio.sendToBack()">
        <SendToBack :size="16" :stroke-width="1.5" />
      </button>
      <button
        class="icon-btn"
        :class="{ on: studio.selectedId && studio.anchorId === studio.selectedId }"
        title="锁定为主角（生成方案围绕它）"
        :disabled="!studio.selected"
        @click="studio.setAnchor()"
      >
        <Crown :size="16" :stroke-width="1.5" />
      </button>
      <button
        class="icon-btn"
        title="移出画布 (Delete)"
        :disabled="!studio.selected"
        @click="studio.selectedId && studio.removeFromCanvas(studio.selectedId)"
      >
        <Trash2 :size="16" :stroke-width="1.5" />
      </button>
    </div>
    <div class="grp">
      <button class="btn btn-ghost btn-sm" :disabled="!studio.placed.length" @click="studio.autoLayout()">
        <LayoutTemplate :size="14" :stroke-width="1.5" />智能排版
      </button>
      <button class="btn btn-ghost btn-sm" :disabled="!studio.placed.length" @click="studio.clearCanvas()">
        <Eraser :size="14" :stroke-width="1.5" />清空
      </button>
      <button class="btn btn-line btn-sm" :disabled="!studio.placed.length" @click="studio.saveCurrent()">
        <BookmarkPlus :size="14" :stroke-width="1.5" />存入画册
      </button>
      <button class="btn btn-ink btn-sm" :disabled="!studio.placed.length || exporting" @click="exportPng">
        <Loader2 v-if="exporting" :size="14" :stroke-width="1.5" class="spin" />
        <Download v-else :size="14" :stroke-width="1.5" />导出 PNG
      </button>
    </div>
  </div>
</template>

<style scoped>
.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}
.grp {
  display: flex;
  align-items: center;
  gap: 2px;
  transition: opacity 0.2s var(--ease);
}
.grp:last-child {
  gap: 6px;
}
.grp.dim {
  opacity: 0.6;
}
.sep {
  width: 1px;
  height: 18px;
  background: var(--line-2);
  margin: 0 6px;
}
</style>
