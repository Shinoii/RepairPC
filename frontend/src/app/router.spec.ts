import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory } from 'vue-router'

import { fetchCurrentUser } from '@/shared/api/auth'
import type { User } from '@/shared/api/auth'
import { ApiError } from '@/shared/api/client'
import { createAppRouter } from './router'

vi.mock('@/shared/api/auth', () => ({
  ensureCsrfCookie: vi.fn(),
  fetchCurrentUser: vi.fn(),
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
}))

const fetchCurrentUserMock = vi.mocked(fetchCurrentUser)

function makeUser(role: User['role']): User {
  return {
    id: 1,
    email: `${role}@example.com`,
    full_name: '',
    role,
    is_active: true,
    telegram_id: null,
    telegram_linked: false,
    date_joined: '2026-01-01T00:00:00Z',
  }
}

describe('router guards', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('redirects anonymous users from protected routes to login with redirect', async () => {
    fetchCurrentUserMock.mockRejectedValue(
      new ApiError('Требуется аутентификация.', 401, 'not_authenticated'),
    )
    const router = createAppRouter(createMemoryHistory())

    await router.push('/users')
    await router.isReady()

    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.redirect).toBe('/users')
  })

  it('allows admin to open users and sends non-admin to access denied', async () => {
    fetchCurrentUserMock.mockResolvedValue({ data: makeUser('admin') })
    const adminRouter = createAppRouter(createMemoryHistory())
    await adminRouter.push('/users')
    await adminRouter.isReady()
    expect(adminRouter.currentRoute.value.name).toBe('users')

    setActivePinia(createPinia())
    fetchCurrentUserMock.mockResolvedValue({ data: makeUser('manager') })
    const managerRouter = createAppRouter(createMemoryHistory())
    await managerRouter.push('/users')
    await managerRouter.isReady()
    expect(managerRouter.currentRoute.value.name).toBe('forbidden')

    await managerRouter.push('/')
    expect(managerRouter.currentRoute.value.name).toBe('home')
  })

  it('does not let authenticated user stay on login and respects safe redirect', async () => {
    fetchCurrentUserMock.mockResolvedValue({ data: makeUser('admin') })
    const router = createAppRouter(createMemoryHistory())
    await router.push('/')
    await router.isReady()

    await router.push('/login?redirect=/users')

    expect(router.currentRoute.value.name).toBe('users')
  })

  it('ignores external redirect after login', async () => {
    fetchCurrentUserMock.mockResolvedValue({ data: makeUser('admin') })
    const router = createAppRouter(createMemoryHistory())
    await router.push('/')
    await router.isReady()

    await router.push('/login?redirect=//evil.example/')

    expect(router.currentRoute.value.name).toBe('home')
  })
})
