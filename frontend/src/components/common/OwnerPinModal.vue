<script setup lang="ts">
import { ref } from 'vue'
import { Loader2, Lock } from 'lucide-vue-next'
import ModalDialog from './ModalDialog.vue'
import { useSessionStore } from '@/stores/session'
import { useUiStore } from '@/stores/ui'

const emit = defineEmits<{ unlocked: [] }>()
const ui = useUiStore()
const session = useSessionStore()
const pin = ref('')

async function submit() {
  if (!pin.value.trim()) return
  const ok = await session.unlockOwner(pin.value.trim())
  if (ok) {
    pin.value = ''
    emit('unlocked')
  }
}
</script>

<template>
  <ModalDialog :open="ui.pinModalOpen" title="解锁私人衣橱" :width="380" @close="ui.pinModalOpen = false">
    <form class="pin-form" @submit.prevent="submit">
      <div class="ic"><Lock :size="20" :stroke-width="1.5" /></div>
      <p class="muted desc">
        输入主人 PIN 口令以访问私人衣橱、体态照片与国模密钥配置。公共推广访客可关闭本窗口继续体验演示模式。
      </p>
      <input
        v-model="pin"
        type="password"
        autocomplete="current-password"
        class="input"
        placeholder="请输入主人 PIN 口令"
        autofocus
      />
      <p v-if="session.pinError" class="err">{{ session.pinError }}</p>
      <button class="btn btn-ink btn-block" type="submit" :disabled="session.unlocking || !pin.trim()">
        <Loader2 v-if="session.unlocking" :size="14" class="spin" />
        确认解锁
      </button>
    </form>
  </ModalDialog>
</template>

<style scoped>
.pin-form {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.ic {
  width: 42px;
  height: 42px;
  border-radius: 50%;
  background: var(--gold-soft);
  color: var(--cocoa);
  display: grid;
  place-items: center;
}
.desc {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.5;
}
.err {
  margin: 0;
  font-size: 12px;
  color: var(--warn);
}
</style>
