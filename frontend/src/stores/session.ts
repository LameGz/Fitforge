import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { setPrivacyGuard } from '@/api/client'
import { sessionApi } from '@/api/v2'
import type { SessionInfo, SessionMode } from '@/types/v2'
import { useUiStore } from './ui'

const PRIVATE_PREFIXES = [
  '/api/items',
  '/api/wishlist',
  '/api/outfits',
  '/api/profile',
  '/api/llm',
  '/api/daily',
  '/api/critic',
  '/api/muse/download/private',
  '/personal-media',
]

function parseShareId(pathname: string): string | null {
  const m = pathname.match(/^\/m\/r\/([^/]+)\/?$/)
  return m ? decodeURIComponent(m[1]) : null
}

function parseDemoArchetype(pathname: string): string | null {
  const m = pathname.match(/^\/m\/demo\/([^/]+)\/?$/)
  return m ? decodeURIComponent(m[1]) : null
}

function wantsPromoFromUrl(): boolean {
  const p = location.pathname
  const q = new URLSearchParams(location.search)
  return (
    p.startsWith('/m/demo') ||
    p.startsWith('/m/r/') ||
    q.get('mode') === 'demo' ||
    q.get('demo') === '1'
  )
}

export const useSessionStore = defineStore('session', () => {
  const ui = useUiStore()

  const ready = ref(false)
  const serverInfo = ref<SessionInfo>({
    mode: 'public_demo',
    public_demo_only: false,
    owner_pin_configured: false,
    owner_unlocked: false,
    app_name: 'Fitforge',
    version: '2.0.0',
  })
  const serverOnline = ref(true)
  /** User-chosen presentation mode (forced to public_demo if server enforces public_demo_only or locked PIN). */
  const requestedMode = ref<SessionMode>(wantsPromoFromUrl() ? 'public_demo' : 'private')
  const shareCritiqueId = ref<string | null>(parseShareId(location.pathname))
  const routeArchetypeId = ref<string | null>(parseDemoArchetype(location.pathname))
  const unlocking = ref(false)
  const pinError = ref('')

  const needsPin = computed(
    () => !serverInfo.value.public_demo_only && serverInfo.value.owner_pin_configured && !serverInfo.value.owner_unlocked,
  )

  const canAccessPrivate = computed(() => {
    if (!serverOnline.value) return false
    if (serverInfo.value.public_demo_only) return false
    if (serverInfo.value.owner_pin_configured && !serverInfo.value.owner_unlocked) return false
    return true
  })

  /** Effective runtime mode for the UI & network guard. */
  const mode = computed<SessionMode>(() => {
    if (shareCritiqueId.value) return 'public_demo'
    if (requestedMode.value === 'public_demo') return 'public_demo'
    return canAccessPrivate.value ? 'private' : 'public_demo'
  })

  const isDemo = computed(() => mode.value === 'public_demo')

  function syncPrivacyGuard() {
    if (isDemo.value) {
      setPrivacyGuard((path) => PRIVATE_PREFIXES.some((prefix) => path.startsWith(prefix)))
    } else {
      setPrivacyGuard(null)
    }
  }

  function syncFromLocation() {
    shareCritiqueId.value = parseShareId(location.pathname)
    routeArchetypeId.value = parseDemoArchetype(location.pathname)
    if (wantsPromoFromUrl()) requestedMode.value = 'public_demo'
    syncPrivacyGuard()
  }

  window.addEventListener('popstate', syncFromLocation)

  async function init() {
    syncFromLocation()
    try {
      const info = await sessionApi.get()
      serverInfo.value = info
      serverOnline.value = true
      if (info.public_demo_only || info.mode === 'public_demo') {
        if (!info.owner_unlocked) requestedMode.value = 'public_demo'
      }
    } catch {
      // Backend offline -> gracefully enter public_demo sandbox so the promo PWA still works!
      serverOnline.value = false
      requestedMode.value = 'public_demo'
    } finally {
      syncPrivacyGuard()
      ready.value = true
    }
  }

  function enterDemo(archetypeId?: string) {
    shareCritiqueId.value = null
    requestedMode.value = 'public_demo'
    if (archetypeId) routeArchetypeId.value = archetypeId
    syncPrivacyGuard()
    if (ui.shell === 'mobile') {
      const target = archetypeId ? `/m/demo/${encodeURIComponent(archetypeId)}` : '/m'
      if (location.pathname !== target) history.pushState({}, '', target)
    }
  }

  function exitShareToDemo() {
    shareCritiqueId.value = null
    requestedMode.value = 'public_demo'
    syncPrivacyGuard()
    history.pushState({}, '', '/m')
  }

  async function requestPrivateMode(): Promise<boolean> {
    if (serverInfo.value.public_demo_only) {
      ui.toast('当前为公开推广部署，仅开放演示沙箱', 'default')
      return false
    }
    if (!serverOnline.value) {
      ui.toast('未连接到本地私人服务（127.0.0.1:8765）', 'error')
      return false
    }
    if (needsPin.value) {
      ui.pinModalOpen = true
      return false
    }
    shareCritiqueId.value = null
    requestedMode.value = 'private'
    syncPrivacyGuard()
    return true
  }

  async function unlockOwner(pin: string): Promise<boolean> {
    unlocking.value = true
    pinError.value = ''
    try {
      const res = await sessionApi.unlock(pin)
      if (res.ok && res.owner_unlocked) {
        serverInfo.value = { ...serverInfo.value, owner_unlocked: true, mode: 'private' }
        requestedMode.value = 'private'
        shareCritiqueId.value = null
        syncPrivacyGuard()
        ui.pinModalOpen = false
        ui.toast('已解锁私人衣橱模式', 'success')
        return true
      }
      pinError.value = '口令不正确'
      return false
    } catch (e) {
      pinError.value = (e as Error).message || '解锁失败'
      return false
    } finally {
      unlocking.value = false
    }
  }

  async function lockOwner() {
    try {
      await sessionApi.lock()
    } catch {
      /* ignore */
    }
    serverInfo.value = { ...serverInfo.value, owner_unlocked: false }
    requestedMode.value = 'public_demo'
    syncPrivacyGuard()
    ui.toast('已锁定并切回推广体验模式')
  }

  return {
    ready,
    serverInfo,
    serverOnline,
    requestedMode,
    shareCritiqueId,
    routeArchetypeId,
    unlocking,
    pinError,
    needsPin,
    canAccessPrivate,
    mode,
    isDemo,
    init,
    enterDemo,
    exitShareToDemo,
    requestPrivateMode,
    unlockOwner,
    lockOwner,
    syncPrivacyGuard,
  }
})
