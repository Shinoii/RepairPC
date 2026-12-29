import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ensureCsrfCookie, logoutRequest } from '@/shared/api/auth'
import type { User } from '@/shared/api/auth'
import { ApiError } from '@/shared/api/client'
import { useAuthStore } from '@/stores/auth'
import AppLayout from './AppLayout.vue'

vi.mock('@/shared/api/auth', () => ({
  ensureCsrfCookie: vi.fn(),
  fetchCurrentUser: vi.fn(),
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
}))

const ensureCsrfCookieMock = vi.mocked(ensureCsrfCookie)
const logoutRequestMock = vi.mocked(logoutRequest)

function makeUser(role: User['role']): User {
  return {
    id: 1,
    email: `${role}@example.com`,
    full_name: role === 'admin' ? 'Анна Админ' : 'Иван Менеджер',
    role,
    is_active: true,
    telegram_id: null,
    telegram_linked: false,
    date_joined: '2026-01-01T00:00:00Z',
  }
}

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'home', component: { template: '<div>home</div>' }, meta: { title: 'Главная' } },
      {
        path: '/users',
        name: 'users',
        component: { template: '<div>users</div>' },
        meta: { title: 'Пользователи' },
      },
      {
        path: '/login',
        name: 'login',
        component: { template: '<div>login</div>' },
        meta: { title: 'Вход' },
      },
    ],
  })
}

async function mountLayout(user: User) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const authStore = useAuthStore()
  authStore.user = user
  authStore.sessionChecked = true

  const router = makeRouter()
  await router.push('/')
  await router.isReady()

  const queryClient = new QueryClient()
  const wrapper = mount(AppLayout, {
    global: {
      plugins: [pinia, PrimeVue, [VueQueryPlugin, { queryClient }], router],
      stubs: {
        RouterView: true,
      },
    },
  })

  return { wrapper, router, authStore }
}

describe('AppLayout', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    ensureCsrfCookieMock.mockResolvedValue(undefined)
  })

  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('shows the users section and profile only for admin', async () => {
    const admin = await mountLayout(makeUser('admin'))

    const adminLinks = admin.wrapper.findAll('.nav-link').map((link) => link.text())
    expect(adminLinks).toEqual(['Главная', 'Пользователи'])
    expect(admin.wrapper.text()).toContain('Анна Админ')
    expect(admin.wrapper.text()).toContain('Администратор')

    const manager = await mountLayout(makeUser('manager'))
    const managerLinks = manager.wrapper.findAll('.nav-link').map((link) => link.text())
    expect(managerLinks).toEqual(['Главная'])
    expect(manager.wrapper.text()).toContain('Иван Менеджер')
    expect(manager.wrapper.text()).toContain('Менеджер')
  })

  it('logs out, clears local session and navigates to login', async () => {
    logoutRequestMock.mockResolvedValue(undefined)
    const { wrapper, router, authStore } = await mountLayout(makeUser('admin'))

    await wrapper.get('.logout-button').trigger('click')
    await flushPromises()

    expect(ensureCsrfCookieMock).toHaveBeenCalledTimes(1)
    expect(logoutRequestMock).toHaveBeenCalledTimes(1)
    expect(authStore.user).toBeNull()
    expect(router.currentRoute.value.name).toBe('login')
  })

  it('shows logout error and keeps session when request fails', async () => {
    logoutRequestMock.mockRejectedValue(
      new ApiError('Нет соединения с сервером.', 0, 'network_error'),
    )
    const { wrapper, router, authStore } = await mountLayout(makeUser('admin'))

    await wrapper.get('.logout-button').trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('Нет соединения с сервером.')
    expect(authStore.user?.role).toBe('admin')
    expect(router.currentRoute.value.name).toBe('home')
  })
})
