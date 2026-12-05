import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { getProfile, updateProfile } from '../api/user'
import type {
  AccessibilityMode,
  LanguageCode,
  MobilityLevel,
  Profile,
  User,
} from '../types'

/** 根元素 class 与契约保持一致 */
const ROOT_CLASS_MAP = {
  elderlyMode: 'mode-elderly',
  visual: 'mode-visual',
  mobility: 'mode-mobility',
  highContrast: 'theme-high-contrast',
} as const

export const useProfileStore = defineStore('profile', () => {
  /* ---------- State（类型化：联合字面量约束取值） ---------- */
  const loaded = ref<boolean>(false)
  const userId = ref<number | null>(null)
  const elderlyMode = ref<boolean>(false)
  const accessibilityMode = ref<AccessibilityMode>('normal')
  const mobilityLevel = ref<MobilityLevel>('free')
  const highContrast = ref<boolean>(false)
  const language = ref<LanguageCode>('zh_CN')
  // 积分余额：积分商城与兑换弹窗共享同一份状态，避免多处各拉一次接口
  const points = ref<number>(0)

  /* ---------- Getters ---------- */
  const isVisual = computed<boolean>(() => accessibilityMode.value === 'visually_impaired')
  const isMobility = computed<boolean>(() => accessibilityMode.value === 'mobility_impaired')
  const rootClasses = computed<Record<string, boolean>>(() => ({
    [ROOT_CLASS_MAP.elderlyMode]: elderlyMode.value,
    [ROOT_CLASS_MAP.visual]: isVisual.value,
    [ROOT_CLASS_MAP.mobility]: isMobility.value,
    [ROOT_CLASS_MAP.highContrast]: highContrast.value,
  }))

  /* ---------- Actions ---------- */
  function syncDom(): void {
    const root = document.documentElement
    root.classList.toggle(ROOT_CLASS_MAP.elderlyMode, elderlyMode.value)
    root.classList.toggle(ROOT_CLASS_MAP.visual, isVisual.value)
    root.classList.toggle(ROOT_CLASS_MAP.mobility, isMobility.value)
    root.classList.toggle(ROOT_CLASS_MAP.highContrast, highContrast.value)
  }

  function apply(p: Profile | null): void {
    if (!p) return
    if (p.user_id !== undefined) userId.value = p.user_id
    if (p.elderly_mode !== undefined) elderlyMode.value = Boolean(p.elderly_mode)
    if (p.accessibility_mode) accessibilityMode.value = p.accessibility_mode
    if (p.mobility_level) mobilityLevel.value = p.mobility_level
    if (p.high_contrast !== undefined) highContrast.value = Boolean(p.high_contrast)
    if (p.language) language.value = p.language
    // points 只认非 undefined：登录返回体没有该字段，不能清成 0
    if (p.points !== undefined) setPoints(p.points)
    syncDom()
  }

  function applyFromUser(user: User | null): void {
    if (!user || user.id === undefined) return
    userId.value = user.id
    apply({
      user_id: user.id,
      elderly_mode: user.elderly_mode ?? 0,
      accessibility_mode: user.accessibility_mode || 'normal',
      mobility_level: user.mobility_level || 'free',
      high_contrast: user.high_contrast ?? 0,
      language: user.language || 'zh_CN',
    })
  }

  async function fetchProfile(): Promise<Profile> {
    const data = await getProfile()
    apply(data)
    loaded.value = true
    return data
  }

  function setPoints(value: number | string): void {
    const n = Math.floor(Number(value))
    points.value = Number.isFinite(n) && n > 0 ? n : 0
  }

  async function fetchPoints(): Promise<number> {
    const data = await getProfile()
    apply(data)
    return points.value
  }

  function deductPoints(amount: number | string): number {
    const n = Math.floor(Number(amount))
    if (!Number.isFinite(n) || n <= 0) return points.value
    setPoints(points.value - n)
    return points.value
  }

  async function saveProfile(patch: Partial<Profile>): Promise<Profile> {
    const data = await updateProfile(patch)
    apply(data)
    return data
  }

  function reset(): void {
    loaded.value = false
    userId.value = null
    elderlyMode.value = false
    accessibilityMode.value = 'normal'
    mobilityLevel.value = 'free'
    highContrast.value = false
    language.value = 'zh_CN'
    points.value = 0
    const root = document.documentElement
    Object.values(ROOT_CLASS_MAP).forEach((cls) => root.classList.remove(cls))
  }

  return {
    loaded, userId, elderlyMode, accessibilityMode, mobilityLevel,
    highContrast, language, isVisual, isMobility, rootClasses, points,
    apply, applyFromUser, fetchProfile, saveProfile, reset,
    fetchPoints, deductPoints, setPoints,
  }
})
