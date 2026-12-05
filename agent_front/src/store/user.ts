import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { getMe } from '../api/auth'
import { useProfileStore } from './profile'
import type { SessionPayload, User } from '../types'

export const useUserStore = defineStore('user', () => {
  const token = ref<string>(localStorage.getItem('token') || '')
  const user = ref<User | null>(JSON.parse(localStorage.getItem('user') || 'null'))

  /** Getter：是否已登录（token 存在即视为登录态，实际有效性由后端 401 兜底） */
  const isLoggedIn = computed<boolean>(() => Boolean(token.value))

  /** Action：写入会话，并即时把登录后返回的模式配置应用到 profile store */
  function setSession(data: SessionPayload): void {
    token.value = data.token
    user.value = data.user
    localStorage.setItem('token', data.token)
    localStorage.setItem('user', JSON.stringify(data.user))

    const profileStore = useProfileStore()
    profileStore.applyFromUser(data.user)
    profileStore.fetchProfile().catch(() => {})
  }

  /** Action：清空会话并重置派生状态 */
  function logout(): void {
    token.value = ''
    user.value = null
    localStorage.removeItem('token')
    localStorage.removeItem('user')
    useProfileStore().reset()
  }

  /** Action：刷新用户信息；本地有缓存时先用缓存即时应用，再后台同步 */
  async function hydrate(): Promise<void> {
    if (!token.value) return
    const profileStore = useProfileStore()
    if (user.value) {
      profileStore.applyFromUser(user.value)
      profileStore.fetchProfile().catch(() => {})
      return
    }
    try {
      user.value = await getMe()
      localStorage.setItem('user', JSON.stringify(user.value))
      profileStore.applyFromUser(user.value)
      profileStore.fetchProfile().catch(() => {})
    } catch {
      logout()
    }
  }

  return { token, user, isLoggedIn, setSession, logout, hydrate }
})
