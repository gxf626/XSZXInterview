import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import request from '@/utils/request'

export type UserInfo = {
  id: number
  username: string
  real_name: string
  phone?: string
  role: string
  class_id?: number
  resume_id?: number
  must_change_password: boolean
  target_position?: string
  target_positions?: string[]
  status: number
}

export const useUserStore = defineStore('user', () => {
  const accessToken = ref(localStorage.getItem('access_token') || '')
  const refreshToken = ref(localStorage.getItem('refresh_token') || '')
  const user = ref<UserInfo | null>(
    localStorage.getItem('user') ? JSON.parse(localStorage.getItem('user') as string) : null,
  )

  const isLogin = computed(() => !!accessToken.value)
  const role = computed(() => user.value?.role || '')

  function persist() {
    localStorage.setItem('access_token', accessToken.value)
    localStorage.setItem('refresh_token', refreshToken.value)
    localStorage.setItem('user', JSON.stringify(user.value))
  }

  async function login(username: string, password: string) {
    const res: any = await request.post('/auth/login', { username, password })
    accessToken.value = res.data.access_token
    refreshToken.value = res.data.refresh_token
    user.value = res.data.user
    persist()
    return res.data
  }

  async function fetchMe() {
    const res: any = await request.get('/users/me')
    user.value = res.data
    persist()
    return res.data
  }

  async function changePassword(old_password: string, new_password: string) {
    await request.post('/auth/change-password', { old_password, new_password })
    if (user.value) {
      user.value.must_change_password = false
      persist()
    }
  }

  function logout() {
    accessToken.value = ''
    refreshToken.value = ''
    user.value = null
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
    localStorage.removeItem('user')
  }

  return { accessToken, refreshToken, user, isLogin, role, login, fetchMe, changePassword, logout }
})
