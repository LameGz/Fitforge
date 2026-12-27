<script setup lang="ts">
import { onMounted } from 'vue'
import DesktopShell from '@/views/desktop/DesktopShell.vue'
import MobileShell from '@/views/mobile/MobileShell.vue'
import ToastHost from '@/components/common/ToastHost.vue'
import OwnerPinModal from '@/components/common/OwnerPinModal.vue'
import { useUiStore } from '@/stores/ui'
import { useSessionStore } from '@/stores/session'
import { useStudioStore } from '@/stores/studio'
import { useLlmStore } from '@/stores/llm'
import { useCriticStore } from '@/stores/critic'

const ui = useUiStore()
const session = useSessionStore()
const studio = useStudioStore()
const llm = useLlmStore()
const critic = useCriticStore()

async function bootPrivate() {
  await studio.bootstrap()
  llm.load()
}

onMounted(async () => {
  // 1. Session-first boot: establish privacy guard BEFORE any private endpoint is ever called!
  await session.init()
  if (session.isDemo) {
    await critic.loadDemo(session.routeArchetypeId)
  } else {
    await Promise.allSettled([bootPrivate(), critic.loadDemo()])
  }
  document.getElementById('boot')?.classList.add('gone')
})
</script>

<template>
  <Transition name="fade" mode="out-in">
    <MobileShell v-if="ui.shell === 'mobile'" key="m" />
    <DesktopShell v-else key="d" />
  </Transition>
  <OwnerPinModal @unlocked="bootPrivate" />
  <ToastHost />
</template>
