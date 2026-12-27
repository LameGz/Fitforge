import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'

export type Shell = 'desktop' | 'mobile'
export type DesktopTab = 'studio' | 'wardrobe' | 'wishlist' | 'profile' | 'llm'
export type MobileTab = 'today' | 'critic' | 'wardrobe' | 'me'
export type MobileOverlay = null | 'llm' | 'profile' | 'wishlist' | 'advisor' | 'onboarding' | 'muse'

export interface Toast {
  id: number
  text: string
  tone: 'default' | 'success' | 'error'
}

const MOBILE_BREAKPOINT = 860

function pathWantsMobile(): boolean {
  const p = location.pathname
  return (
    p === '/m' ||
    p.startsWith('/m/') ||
    location.hash.startsWith('#/m') ||
    new URLSearchParams(location.search).get('view') === 'mobile'
  )
}

export const useUiStore = defineStore('ui', () => {
  const viewportW = ref(window.innerWidth)
  /** explicit override from the 手机视图 / 桌面视图 toggle (null = auto) */
  const forced = ref<Shell | null>(pathWantsMobile() ? 'mobile' : null)
  const desktopTab = ref<DesktopTab>('studio')
  const mobileTab = ref<MobileTab>('today')
  const mobileOverlay = ref<MobileOverlay>(null)
  const museModalOpen = ref(false)
  const pinModalOpen = ref(false)
  const toasts = ref<Toast[]>([])
  let toastSeq = 0

  const shell = computed<Shell>(() => forced.value ?? (viewportW.value < MOBILE_BREAKPOINT ? 'mobile' : 'desktop'))
  /** desktop browser previewing the mobile shell inside a device frame */
  const framed = computed(() => shell.value === 'mobile' && viewportW.value >= MOBILE_BREAKPOINT)

  let raf = 0
  window.addEventListener('resize', () => {
    cancelAnimationFrame(raf)
    raf = requestAnimationFrame(() => (viewportW.value = window.innerWidth))
  })
  window.addEventListener('popstate', () => {
    forced.value = pathWantsMobile() ? 'mobile' : forced.value === 'mobile' ? null : forced.value
  })

  function setShell(next: Shell) {
    forced.value = next === 'mobile' ? 'mobile' : viewportW.value < MOBILE_BREAKPOINT ? 'desktop' : null
    const target = next === 'mobile' ? '/m' : '/'
    if (location.pathname !== target) history.pushState({}, '', target)
  }

  function toast(text: string, tone: Toast['tone'] = 'default', ms = 2600) {
    const id = ++toastSeq
    toasts.value.push({ id, text, tone })
    window.setTimeout(() => (toasts.value = toasts.value.filter((t) => t.id !== id)), ms)
  }

  watch(shell, (s) => document.documentElement.setAttribute('data-shell', s), { immediate: true })

  return {
    viewportW,
    forced,
    shell,
    framed,
    desktopTab,
    mobileTab,
    mobileOverlay,
    museModalOpen,
    pinModalOpen,
    toasts,
    setShell,
    toast,
  }
})
