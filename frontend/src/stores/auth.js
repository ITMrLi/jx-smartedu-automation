import { defineStore } from 'pinia'
import { ref } from 'vue'
import { authApi } from '@/api'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem('jx_token') || '')

  const isLoggedIn = () => !!token.value

  const login = async (username, password) => {
    const { data } = await authApi.login(username, password)
    token.value = data.access_token
    localStorage.setItem('jx_token', data.access_token)
    return data
  }

  const logout = () => {
    token.value = ''
    localStorage.removeItem('jx_token')
  }

  return { token, isLoggedIn, login, logout }
})
