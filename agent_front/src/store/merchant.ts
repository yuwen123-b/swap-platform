import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { getMerchantInfo } from '../api/merchant'
import type { MerchantInfo, MerchantInfoResult } from '../types'

/**
 * 商家身份缓存（工作台守卫与 5 个页面共用）。
 * 缓存失效靠 token 指纹：token 变了就自动作废，避免「A 账号看到 B 账号店铺」。
 * fetchInfo 一律带 skipErrorToast —— 路由守卫调用时弹错会干扰导航。
 */
export const useMerchantStore = defineStore('merchant', () => {
  /* ---------- State ---------- */
  const loaded = ref<boolean>(false)
  const enabled = ref<boolean>(true)
  const info = ref<MerchantInfo | null>(null)
  const ownerToken = ref<string>('')

  /* ---------- Getters ---------- */
  const status = computed<number | null>(() => (info.value ? Number(info.value.status) : null))
  const isMerchant = computed<boolean>(() => Boolean(info.value))
  /** 1 = 已通过审核：只有这个状态能进工作台 */
  const isApproved = computed<boolean>(() => status.value === 1)

  /* ---------- Actions ---------- */
  function apply(data: MerchantInfoResult | null, token = ''): void {
    info.value = data?.merchant || null
    // enabled 只认「明确为 false」：老后端不返回该字段时不能判成关闭
    enabled.value = data?.enabled !== false
    ownerToken.value = token
    loaded.value = true
  }

  /** 取商家信息；失败时不写入任何状态，避免一次网络抖动把商家踢回入驻页 */
  async function fetchInfo(force = false): Promise<MerchantInfoResult> {
    const token = localStorage.getItem('token') || ''
    if (!force && loaded.value && ownerToken.value === token) {
      return { merchant: info.value, enabled: enabled.value }
    }
    const data = await getMerchantInfo({ skipErrorToast: true })
    apply(data, token)
    return data
  }

  function reset(): void {
    loaded.value = false
    enabled.value = true
    info.value = null
    ownerToken.value = ''
  }

  return { loaded, enabled, info, ownerToken, status, isMerchant, isApproved, apply, fetchInfo, reset }
})
