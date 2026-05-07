import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getMe, login as loginApi } from '@/api/modules'

interface UserInfo {
  id: number
  username: string
  email: string
  full_name: string | null
  role: string
  department: string | null
  is_active: boolean
}

export const useUserStore = defineStore('user', () => {
  const token = ref(localStorage.getItem('token') || '')
  const userInfo = ref<UserInfo | null>(null)
  const loading = ref(false)

  async function login(username: string, password: string) {
    const res = await loginApi({ username, password })
    token.value = res.data.access_token
    localStorage.setItem('token', token.value)
    await fetchUserInfo()
  }

  async function fetchUserInfo() {
    if (loading.value) return // Prevent double-fetch on HMR
    loading.value = true
    try {
      const res = await getMe()
      userInfo.value = res.data as UserInfo
    } catch {
      logout()
    } finally {
      loading.value = false
    }
  }

  function logout() {
    token.value = ''
    userInfo.value = null
    localStorage.removeItem('token')
    // Use router instead of hard redirect to avoid HMR issues
    if (typeof window !== 'undefined') {
      window.location.href = '/login'
    }
  }

  return { token, userInfo, loading, login, fetchUserInfo, logout }
})
