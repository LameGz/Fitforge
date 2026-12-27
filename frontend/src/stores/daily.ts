import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { dailyApi, museApi } from '@/api/v2'
import type { CheckinInput, DailyCalendar, MuseStatus, SignatureFormula } from '@/types/v2'
import { useStudioStore } from './studio'
import { useUiStore } from './ui'

function currentMonthStr(): string {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
}

export const useDailyStore = defineStore('daily', () => {
  const ui = useUiStore()
  const studio = useStudioStore()

  const month = ref(currentMonthStr())
  const calendar = ref<DailyCalendar>({
    month: month.value,
    events: [],
    streak_days: 0,
    laundry_items: [],
    formulas: [],
  })
  const formulas = ref<SignatureFormula[]>([])
  const loading = ref(false)
  const checkingIn = ref(false)

  const museStatus = ref<MuseStatus | null>(null)
  const museLoading = ref(false)
  const museRebuilding = ref(false)

  const promotedFormulas = computed(() => formulas.value.filter((f) => f.promoted))
  const candidateFormulas = computed(() => formulas.value.filter((f) => !f.promoted))
  const laundryCount = computed(() => calendar.value.laundry_items.length)

  async function loadCalendar(targetMonth = month.value) {
    month.value = targetMonth
    loading.value = true
    try {
      const data = await dailyApi.calendar(targetMonth)
      calendar.value = data
      if (data.formulas.length) formulas.value = data.formulas
    } catch {
      /* ignore when offline or demo mode */
    } finally {
      loading.value = false
    }
  }

  async function loadFormulas() {
    try {
      formulas.value = await dailyApi.formulas()
    } catch {
      /* ignore */
    }
  }

  async function checkin(input: CheckinInput) {
    if (!input.item_ids.length) {
      ui.toast('请先在画布放上今天穿的衣物', 'error')
      return false
    }
    checkingIn.value = true
    try {
      await dailyApi.checkin(input)
      await Promise.allSettled([loadCalendar(month.value), loadFormulas(), studio.refreshItems()])
      ui.toast('今日穿搭已打卡，穿着次数与洗护状态已更新', 'success')
      return true
    } catch (e) {
      ui.toast((e as Error).message || '打卡失败', 'error')
      return false
    } finally {
      checkingIn.value = false
    }
  }

  async function setLaundry(itemId: string, inLaundry: boolean) {
    try {
      await dailyApi.laundry(itemId, inLaundry)
      await Promise.allSettled([loadCalendar(month.value), studio.refreshItems()])
      ui.toast(inLaundry ? '已放入脏衣篮' : '已洗净归位，可重新搭配', 'success')
    } catch (e) {
      ui.toast((e as Error).message || '更新洗衣状态失败', 'error')
    }
  }

  async function loadMuseStatus() {
    museLoading.value = true
    try {
      museStatus.value = await museApi.status()
    } catch {
      museStatus.value = null
    } finally {
      museLoading.value = false
    }
  }

  async function rebuildMuse() {
    museRebuilding.value = true
    try {
      await museApi.rebuild()
      await loadMuseStatus()
      ui.toast('Muse 纯图片 JSON 套件已重新构建完成', 'success')
    } catch (e) {
      ui.toast((e as Error).message || '构建失败', 'error')
    } finally {
      museRebuilding.value = false
    }
  }

  return {
    month,
    calendar,
    formulas,
    promotedFormulas,
    candidateFormulas,
    laundryCount,
    loading,
    checkingIn,
    museStatus,
    museLoading,
    museRebuilding,
    loadCalendar,
    loadFormulas,
    checkin,
    setLaundry,
    loadMuseStatus,
    rebuildMuse,
  }
})
