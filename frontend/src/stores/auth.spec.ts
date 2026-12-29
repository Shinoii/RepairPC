import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import {
  ensureCsrfCookie,
  fetchCurrentUser,
  loginRequest,
  logoutRequest,
} from '@/shared/api/auth'
import type { User } from '@/shared/api/auth'
import { ApiError } from '@/shared/api/client'
import { useAuthStore } from './auth'

vi.mock('@/shared/api/auth', () => ({
  ensureCsrfCookie: vi.fn(),
  fetchCurrentUser: vi.fn(),
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
}))

const ensureCsrfCookieMock = vi.mocked(ensureCsrfCookie)
const fetchCurrentUserMock = vi.mocked(fetchCurrentUser)
const loginRequestMock = vi.mocked(loginRequest)
const logoutRequestMock = vi.mocked(logoutRequest)

const adminUser: User = {
  id: 1,
  email: 'admin@example.com',
  full_name: 'Анна Админ',
  role: 'admin',
  is_active: true,
  telegram_id: 1001,
  telegram_linked: true,
  date_joined: '2026-01-01T00:00:00Z',
}

describe('useAuthStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('restores the current user once and exposes role helpers', async () => {
    fetchCurrentUserMock.mockResolvedValue({ data: adminUser })
    const store = useAuthStore()

    await store.restoreSession()
    await store.restoreSession()

    expect(fetchCurrentUserMock).toHaveBeenCalledTimes(1)
    expect(store.user).toEqual(adminUser)
    expect(store.isAuthenticated).toBe(true)
    expect(store.isAdmin).toBe(true)
    expect(store.sessionChecked).toBe(true)
    expect(store.restoreError).toBeNull()
  })

  it('treats 401 during restore as an anonymous session', async () => {
    fetchCurrentUserMock.mockRejectedValue(
      new ApiError('Требуется аутентификация.', 401, 'not_authenticated'),
    )
    const store = useAuthStore()

    await store.restoreSession()

    expect(store.user).toBeNull()
    expect(store.isAuthenticated).toBe(false)
    expect(store.sessionChecked).toBe(true)
    expect(store.restoreError).toBeNull()
  })

  it('keeps a restore error for non-auth failures', async () => {
    fetchCurrentUserMock.mockRejectedValue(
      new ApiError('Нет соединения с сервером.', 0, 'network_error'),
    )
    const store = useAuthStore()

    await store.restoreSession()

    expect(store.user).toBeNull()
    expect(store.sessionChecked).toBe(true)
    expect(store.restoreError).toBe('Нет соединения с сервером.')
  })

  it('logs in after preparing CSRF and logs out clearing the session', async () => {
    ensureCsrfCookieMock.mockResolvedValue(undefined)
    loginRequestMock.mockResolvedValue({ data: adminUser })
    logoutRequestMock.mockResolvedValue(undefined)
    const store = useAuthStore()

    const loggedIn = await store.login({
      email: 'admin@example.com',
      password: 'strong-password-123',
    })

    expect(ensureCsrfCookieMock).toHaveBeenCalledTimes(1)
    expect(loginRequestMock).toHaveBeenCalledWith({
      email: 'admin@example.com',
      password: 'strong-password-123',
    })
    expect(loggedIn).toEqual(adminUser)
    expect(store.user).toEqual(adminUser)
    expect(store.sessionChecked).toBe(true)

    await store.logout()

    expect(ensureCsrfCookieMock).toHaveBeenCalledTimes(2)
    expect(logoutRequestMock).toHaveBeenCalledTimes(1)
    expect(store.user).toBeNull()
    expect(store.isAuthenticated).toBe(false)
    expect(store.sessionChecked).toBe(true)
  })
})
