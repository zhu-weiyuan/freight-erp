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

  async function login(username: string, password: string) {
    const res = await loginApi({ username, password })
    token.value = res.data.access_token
    localStorage.setItem('token', token.value)
    await fetchUserInfo()
  }

  async function fetchUserInfo() {
    try {
      const res = await getMe()
      userInfo.value = res.data
    } catch {
      logout()
    }
  }

  function logout() {
    token.value = ''
    userInfo.value = null
    localStorage.removeItem('token')
    window.location.href = '/login'
  }

  return { token, userInfo, login, fetchUserInfo, logout }
})
