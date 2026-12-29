import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import {
  ensureCsrfCookie,
  fetchCurrentUser,
  loginRequest,
  logoutRequest,
} from '@/shared/api/auth'
import type { LoginPayload, User } from '@/shared/api/auth'
import { ApiError } from '@/shared/api/client'
import { getErrorMessage } from '@/shared/api/errors'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(null)
  const sessionChecked = ref(false)
  const restoring = ref(false)
  const restoreError = ref<string | null>(null)
  let restorePromise: Promise<void> | null = null

  const isAuthenticated = computed(() => user.value !== null)
  const isAdmin = computed(() => user.value?.role === 'admin')

  async function restoreSession(options: { force?: boolean } = {}): Promise<void> {
    if (sessionChecked.value && !options.force) {
      return
    }
    if (restorePromise) {
      return restorePromise
    }

    restoring.value = true
    restoreError.value = null
    restorePromise = (async () => {
      try {
        const response = await fetchCurrentUser()
        user.value = response.data
      } catch (error) {
        user.value = null
        if (!(error instanceof ApiError && (error.status === 401 || error.status === 403))) {
          restoreError.value = getErrorMessage(error, 'Не удалось проверить сессию.')
        }
      } finally {
        sessionChecked.value = true
        restoring.value = false
        restorePromise = null
      }
    })()

    return restorePromise
  }

  async function login(payload: LoginPayload): Promise<User> {
    restoreError.value = null
    await ensureCsrfCookie()
    const response = await loginRequest(payload)
    user.value = response.data
    sessionChecked.value = true
    return response.data
  }

  async function logout(): Promise<void> {
    await ensureCsrfCookie()
    await logoutRequest()
    user.value = null
    sessionChecked.value = true
    restoreError.value = null
  }

  function clearSession(): void {
    user.value = null
    sessionChecked.value = true
  }

  return {
    user,
    sessionChecked,
    restoring,
    restoreError,
    isAuthenticated,
    isAdmin,
    restoreSession,
    login,
    logout,
    clearSession,
  }
})
