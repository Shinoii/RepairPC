import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ensureCsrfCookie, loginRequest } from '@/shared/api/auth'
import type { User } from '@/shared/api/auth'
import { ApiError } from '@/shared/api/client'
import { useAuthStore } from '@/stores/auth'
import LoginPage from './LoginPage.vue'

vi.mock('@/shared/api/auth', () => ({
  ensureCsrfCookie: vi.fn(),
  fetchCurrentUser: vi.fn(),
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
}))

const ensureCsrfCookieMock = vi.mocked(ensureCsrfCookie)
const loginRequestMock = vi.mocked(loginRequest)

const managerUser: User = {
  id: 2,
  email: 'manager@example.com',
  full_name: 'Иван Менеджер',
  role: 'manager',
  is_active: true,
  telegram_id: null,
  telegram_linked: false,
  date_joined: '2026-01-01T00:00:00Z',
}

async function mountLoginPage(path = '/login') {
  const pinia = createPinia()
  setActivePinia(pinia)
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/login', name: 'login', component: LoginPage },
      { path: '/', name: 'home', component: { template: '<div>home</div>' } },
      { path: '/users', name: 'users', component: { template: '<div>users</div>' } },
    ],
  })
  await router.push(path)
  await router.isReady()

  const queryClient = new QueryClient()
  const wrapper = mount(LoginPage, {
    global: {
      plugins: [pinia, PrimeVue, [VueQueryPlugin, { queryClient }], router],
    },
  })
  return { wrapper, router, queryClient }
}

describe('LoginPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    ensureCsrfCookieMock.mockResolvedValue(undefined)
  })

  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('validates required fields before sending a request', async () => {
    const { wrapper } = await mountLoginPage()

    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(wrapper.text()).toContain('Укажите email.')
    expect(wrapper.text()).toContain('Укажите пароль.')
    expect(loginRequestMock).not.toHaveBeenCalled()
  })

  it('logs in and navigates to a safe redirect target', async () => {
    loginRequestMock.mockResolvedValue({ data: managerUser })
    const { wrapper, router } = await mountLoginPage('/login?redirect=/users')

    await wrapper.get('#login-email').setValue('  manager@example.com ')
    await wrapper.get('#login-password').setValue('strong-password-123')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(loginRequestMock).toHaveBeenCalledWith({
      email: 'manager@example.com',
      password: 'strong-password-123',
    })
    expect(router.currentRoute.value.name).toBe('users')
    expect(useAuthStore().user).toEqual(managerUser)
  })

  it('shows an error for invalid credentials and keeps entered values', async () => {
    loginRequestMock.mockRejectedValue(
      new ApiError('Не удалось аутентифицироваться.', 401, 'authentication_failed'),
    )
    const { wrapper, router } = await mountLoginPage()

    await wrapper.get('#login-email').setValue('manager@example.com')
    await wrapper.get('#login-password').setValue('wrong-password')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(wrapper.text()).toContain('Неверный email или пароль.')
    expect((wrapper.get('#login-email').element as HTMLInputElement).value).toBe(
      'manager@example.com',
    )
    expect(router.currentRoute.value.name).toBe('login')
  })

  it('shows field validation errors returned by the API', async () => {
    loginRequestMock.mockRejectedValue(
      new ApiError('Переданные данные некорректны.', 400, 'validation_error', {
        email: ['Введите корректный email.'],
      }),
    )
    const { wrapper } = await mountLoginPage()

    await wrapper.get('#login-email').setValue('manager@example.com')
    await wrapper.get('#login-password').setValue('strong-password-123')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(wrapper.text()).toContain('Введите корректный email.')
  })
})
