import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/shared/api/client'
import { fetchHealth } from '@/shared/api/health'
import HomePage from './HomePage.vue'

vi.mock('@/shared/api/health', () => ({
  fetchHealth: vi.fn(),
}))

const fetchHealthMock = vi.mocked(fetchHealth)

function mountHomePage() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  })
  return mount(HomePage, {
    global: {
      plugins: [PrimeVue, [VueQueryPlugin, { queryClient }]],
    },
  })
}

describe('HomePage', () => {
  beforeEach(() => {
    fetchHealthMock.mockReset()
  })

  it('shows the available API state', async () => {
    fetchHealthMock.mockResolvedValue({ data: { status: 'ok' } })

    const wrapper = mountHomePage()
    await flushPromises()

    expect(wrapper.get('h2').text()).toBe('Состояние системы')
    expect(wrapper.text()).toContain('Доступен')
    expect(wrapper.text()).toContain('Backend и база данных доступны.')
  })

  it('shows the API error message', async () => {
    fetchHealthMock.mockRejectedValue(
      new ApiError('Нет соединения с сервером.', 0, 'network_error'),
    )

    const wrapper = mountHomePage()
    await flushPromises()

    expect(wrapper.text()).toContain('Недоступен')
    expect(wrapper.text()).toContain('Нет соединения с сервером.')
  })

  it('repeats the health check on button click', async () => {
    fetchHealthMock.mockResolvedValue({ data: { status: 'ok' } })

    const wrapper = mountHomePage()
    await flushPromises()
    await wrapper.get('button').trigger('click')
    await flushPromises()

    expect(fetchHealthMock).toHaveBeenCalledTimes(2)
  })
})
