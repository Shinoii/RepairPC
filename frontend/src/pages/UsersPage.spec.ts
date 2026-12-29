import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { User } from '@/shared/api/auth'
import { ApiError } from '@/shared/api/client'
import {
  createTelegramInvite,
  createUser,
  fetchUsers,
  unlinkTelegram,
  updateUser,
} from '@/shared/api/users'
import { useAuthStore } from '@/stores/auth'
import UsersPage from './UsersPage.vue'

vi.mock('@/shared/api/users', () => ({
  fetchUsers: vi.fn(),
  createUser: vi.fn(),
  updateUser: vi.fn(),
  createTelegramInvite: vi.fn(),
  unlinkTelegram: vi.fn(),
}))

vi.mock('@/shared/api/auth', () => ({
  ensureCsrfCookie: vi.fn(),
  fetchCurrentUser: vi.fn(),
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
}))

const fetchUsersMock = vi.mocked(fetchUsers)
const createUserMock = vi.mocked(createUser)
const updateUserMock = vi.mocked(updateUser)
const createTelegramInviteMock = vi.mocked(createTelegramInvite)
const unlinkTelegramMock = vi.mocked(unlinkTelegram)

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

const managerUser: User = {
  id: 2,
  email: 'manager@example.com',
  full_name: 'Иван Менеджер',
  role: 'manager',
  is_active: true,
  telegram_id: null,
  telegram_linked: false,
  date_joined: '2026-01-02T00:00:00Z',
}

const blockedUser: User = {
  id: 3,
  email: 'blocked@example.com',
  full_name: 'Пётр Заблокированный',
  role: 'executor',
  is_active: false,
  telegram_id: null,
  telegram_linked: false,
  date_joined: '2026-01-03T00:00:00Z',
}

function listResponse(users: User[], page = 1, pageSize = 20) {
  return {
    data: users,
    meta: {
      pagination: {
        page,
        page_size: pageSize,
        total_items: users.length,
        total_pages: users.length === 0 ? 0 : 1,
      },
    },
  }
}

const mountedWrappers: Array<{ unmount: () => void }> = []

async function mountUsersPage(users: User[] = [adminUser, managerUser, blockedUser]) {
  fetchUsersMock.mockResolvedValue(listResponse(users))

  const pinia = createPinia()
  setActivePinia(pinia)
  const authStore = useAuthStore()
  authStore.user = adminUser
  authStore.sessionChecked = true

  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'home', component: { template: '<div>home</div>' } },
      { path: '/users', name: 'users', component: UsersPage },
      { path: '/login', name: 'login', component: { template: '<div>login</div>' } },
      { path: '/forbidden', name: 'forbidden', component: { template: '<div>forbidden</div>' } },
    ],
  })
  await router.push('/users')
  await router.isReady()

  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  })
  const wrapper = mount(UsersPage, {
    attachTo: document.body,
    global: {
      plugins: [pinia, PrimeVue, [VueQueryPlugin, { queryClient }], router],
    },
  })
  mountedWrappers.push(wrapper)
  await flushPromises()

  return { wrapper, router, queryClient, authStore }
}

function setInput(selector: string, value: string): void {
  const input = document.body.querySelector<HTMLInputElement>(selector)
  if (!input) {
    throw new Error(`Input not found: ${selector}`)
  }
  input.value = value
  input.dispatchEvent(new Event('input', { bubbles: true }))
}

function getDialog(): HTMLElement {
  const dialog = document.body.querySelector<HTMLElement>('.p-dialog')
  if (!dialog) {
    throw new Error('Dialog not found')
  }
  return dialog
}

function findButton(scope: ParentNode, text: string): HTMLButtonElement {
  const buttons = Array.from(scope.querySelectorAll<HTMLButtonElement>('button'))
  const button = buttons.find((item) => item.textContent?.includes(text))
  if (!button) {
    throw new Error(`Button not found: ${text}`)
  }
  return button
}

async function submitDialogForm(): Promise<void> {
  const dialog = getDialog()
  const form = dialog.querySelector<HTMLFormElement>('form.dialog-form')
  if (!form) {
    throw new Error('Dialog form not found')
  }
  form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
  await flushPromises()
}

describe('UsersPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  afterEach(() => {
    while (mountedWrappers.length > 0) {
      mountedWrappers.pop()?.unmount()
    }
    document.body.innerHTML = ''
  })

  it('loads and renders users with role, status and Telegram binding', async () => {
    const { wrapper } = await mountUsersPage()

    const [params] = fetchUsersMock.mock.calls[0] ?? []
    expect(params).toEqual({
      page: 1,
      pageSize: 20,
      search: undefined,
      role: undefined,
      isActive: undefined,
      ordering: 'email',
    })
    expect(wrapper.text()).toContain('Анна Админ')
    expect(wrapper.text()).toContain('admin@example.com')
    expect(wrapper.text()).toContain('Администратор')
    expect(wrapper.text()).toContain('Менеджер')
    expect(wrapper.text()).toContain('Исполнитель')
    expect(wrapper.text()).toContain('Заблокирован')
    expect(wrapper.text()).toContain('Привязан')
    expect(wrapper.text()).toContain('ID 1001')
    expect(wrapper.text()).toContain('Не привязан')
    expect(
      wrapper.find('button[aria-label="Отвязать Telegram от Анна Админ"]').exists(),
    ).toBe(true)
    expect(
      wrapper.find('button[aria-label="Пригласить Иван Менеджер в Telegram"]').exists(),
    ).toBe(true)
  })

  it('sends search and resets filters', async () => {
    const { wrapper } = await mountUsersPage()

    await wrapper.get('#users-search').setValue('  Иван  ')
    await wrapper.get('.filter-bar').trigger('submit')
    await flushPromises()

    const searchParams = fetchUsersMock.mock.calls.at(-1)?.[0]
    expect(searchParams).toEqual(
      expect.objectContaining({ page: 1, search: 'Иван', ordering: 'email' }),
    )

    const resetButton = wrapper.findAll('button').find((button) => button.text().includes('Сбросить'))
    expect(resetButton).toBeDefined()
    await resetButton?.trigger('click')
    await flushPromises()

    const resetParams = fetchUsersMock.mock.calls.at(-1)?.[0]
    expect(resetParams).toEqual(
      expect.objectContaining({ page: 1, search: undefined, role: undefined }),
    )
    expect((wrapper.get('#users-search').element as HTMLInputElement).value).toBe('')
  })

  it('validates the create form and creates a user', async () => {
    createUserMock.mockResolvedValue({
      data: {
        id: 10,
        email: 'new.user@example.com',
        full_name: 'Новый Сотрудник',
        role: 'executor',
        is_active: true,
        telegram_id: null,
        telegram_linked: false,
        date_joined: '2026-01-10T00:00:00Z',
      },
    })
    const { wrapper } = await mountUsersPage()

    const createButton = wrapper
      .findAll('button')
      .find((button) => button.text().includes('Создать пользователя'))
    expect(createButton).toBeDefined()
    await createButton?.trigger('click')
    await flushPromises()
    await nextTick()

    expect(getDialog().textContent).toContain('Новый пользователь')

    await submitDialogForm()
    expect(createUserMock).not.toHaveBeenCalled()
    expect(getDialog().textContent).toContain('Укажите email.')
    expect(getDialog().textContent).toContain('Укажите пароль.')
    expect(getDialog().textContent).toContain('Повторите пароль.')

    setInput('#user-email', 'new.user@example.com')
    setInput('#user-full-name', 'Новый Сотрудник')
    setInput('#user-password', 'very-strong-password-123')
    setInput('#user-password-confirm', 'very-strong-password-123')
    await submitDialogForm()

    expect(createUserMock).toHaveBeenCalledWith({
      email: 'new.user@example.com',
      full_name: 'Новый Сотрудник',
      role: 'executor',
      password: 'very-strong-password-123',
    })
    expect(wrapper.text()).toContain('Пользователь new.user@example.com создан.')
  })

  it('edits a user and shows server conflict message', async () => {
    updateUserMock.mockResolvedValue({
      data: { ...managerUser, full_name: 'Иван Обновлённый' },
    })
    const { wrapper } = await mountUsersPage()

    await wrapper.get('button[aria-label="Редактировать Иван Менеджер"]').trigger('click')
    await flushPromises()
    await nextTick()

    const dialog = getDialog()
    const fullNameInput = dialog.querySelector<HTMLInputElement>('#user-full-name')
    expect(fullNameInput?.value).toBe('Иван Менеджер')
    setInput('#user-full-name', 'Иван Обновлённый')
    await submitDialogForm()

    expect(updateUserMock).toHaveBeenCalledWith(2, {
      full_name: 'Иван Обновлённый',
      role: 'manager',
      is_active: true,
    })
    expect(wrapper.text()).toContain('Изменения сохранены.')

    updateUserMock.mockRejectedValue(
      new ApiError(
        'Нельзя снять роль или заблокировать последнего активного администратора.',
        409,
        'last_admin_protected',
      ),
    )
    await wrapper.get('button[aria-label="Редактировать Анна Админ"]').trigger('click')
    await flushPromises()
    await nextTick()
    await submitDialogForm()

    expect(getDialog().textContent).toContain(
      'Нельзя снять роль или заблокировать последнего активного администратора.',
    )
  })

  it('generates and copies a Telegram invite link', async () => {
    const writeText = vi.fn<(text: string) => Promise<void>>().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText },
      configurable: true,
    })
    createTelegramInviteMock.mockResolvedValue({
      data: {
        invite_url: 'https://t.me/repair_pc_test_bot?start=secret-token',
        expires_at: '2026-12-29T12:00:00Z',
      },
    })
    const { wrapper } = await mountUsersPage()

    await wrapper.get('button[aria-label="Пригласить Иван Менеджер в Telegram"]').trigger('click')
    await flushPromises()
    await nextTick()

    expect(createTelegramInviteMock).toHaveBeenCalledWith(2)
    const dialog = getDialog()
    expect(dialog.textContent).toContain('Приглашение в Telegram')
    expect(dialog.textContent).toContain('по времени компании')
    expect(dialog.querySelector<HTMLInputElement>('#invite-link')?.value).toBe(
      'https://t.me/repair_pc_test_bot?start=secret-token',
    )

    findButton(dialog, 'Скопировать ссылку').click()
    await flushPromises()

    expect(writeText).toHaveBeenCalledWith(
      'https://t.me/repair_pc_test_bot?start=secret-token',
    )
    expect(dialog.textContent).toContain('Ссылка скопирована в буфер обмена.')
  })

  it('shows an error when Telegram invite cannot be created', async () => {
    createTelegramInviteMock.mockRejectedValue(
      new ApiError('Не задано имя Telegram-бота.', 503, 'telegram_not_configured'),
    )
    const { wrapper } = await mountUsersPage()

    await wrapper.get('button[aria-label="Пригласить Иван Менеджер в Telegram"]').trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('Не задано имя Telegram-бота.')
  })

  it('confirms and unlinks Telegram account', async () => {
    unlinkTelegramMock.mockResolvedValue(undefined)
    const { wrapper } = await mountUsersPage()

    await wrapper.get('button[aria-label="Отвязать Telegram от Анна Админ"]').trigger('click')
    await flushPromises()
    await nextTick()

    const dialog = getDialog()
    expect(dialog.textContent).toContain('Отвязать Telegram от пользователя')
    findButton(dialog, 'Отвязать Telegram').click()
    await flushPromises()

    expect(unlinkTelegramMock).toHaveBeenCalledWith(1)
    expect(wrapper.text()).toContain('Telegram отвязан от пользователя Анна Админ.')
  })

  it('shows list error state and retries loading', async () => {
    fetchUsersMock
      .mockRejectedValueOnce(new ApiError('Нет соединения с сервером.', 0, 'network_error'))
      .mockResolvedValueOnce(listResponse([adminUser]))

    const pinia = createPinia()
    setActivePinia(pinia)
    const authStore = useAuthStore()
    authStore.user = adminUser
    authStore.sessionChecked = true

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    })
    const wrapper = mount(UsersPage, {
      attachTo: document.body,
      global: {
        plugins: [pinia, PrimeVue, [VueQueryPlugin, { queryClient }]],
      },
    })
    mountedWrappers.push(wrapper)
    await flushPromises()

    expect(wrapper.text()).toContain('Не удалось загрузить пользователей')
    expect(wrapper.text()).toContain('Нет соединения с сервером.')

    const retryButton = wrapper
      .findAll('button')
      .find((button) => button.text().includes('Повторить'))
    expect(retryButton).toBeDefined()
    await retryButton?.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('Анна Админ')
    expect(fetchUsersMock).toHaveBeenCalledTimes(2)
  })
})
