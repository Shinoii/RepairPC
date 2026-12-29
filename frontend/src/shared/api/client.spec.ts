import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError, apiRequest } from './client'

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

describe('apiRequest', () => {
  beforeEach(() => {
    document.cookie = 'csrftoken=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/'
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('sends relative requests with credentials and returns parsed JSON', async () => {
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(jsonResponse({ data: { status: 'ok' } }))
    vi.stubGlobal('fetch', fetchMock)

    const result = await apiRequest<{ data: { status: string } }>('/health/')

    expect(result).toEqual({ data: { status: 'ok' } })
    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [url, init] = fetchMock.mock.calls[0] ?? []
    expect(url).toBe('/api/v1/health/')
    expect(init?.method).toBe('GET')
    expect(init?.credentials).toBe('include')
  })

  it('adds CSRF header from cookie for state-changing requests', async () => {
    document.cookie = 'csrftoken=test-token; path=/'
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(jsonResponse({ data: {} }))
    vi.stubGlobal('fetch', fetchMock)

    await apiRequest('/example/', { method: 'POST', body: { name: 'test' } })

    const [, init] = fetchMock.mock.calls[0] ?? []
    const headers = init?.headers as Headers
    expect(headers.get('X-CSRFToken')).toBe('test-token')
    expect(headers.get('Content-Type')).toBe('application/json')
    expect(init?.body).toBe(JSON.stringify({ name: 'test' }))
  })

  it('converts error envelopes into ApiError', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn<typeof fetch>().mockResolvedValue(
        jsonResponse(
          {
            error: {
              code: 'validation_error',
              message: 'Переданные данные некорректны.',
              details: { field: ['Недопустимое значение.'] },
            },
          },
          400,
        ),
      ),
    )

    const promise = apiRequest('/example/', { method: 'POST' })

    await expect(promise).rejects.toBeInstanceOf(ApiError)
    await expect(promise).rejects.toMatchObject({
      status: 400,
      code: 'validation_error',
      message: 'Переданные данные некорректны.',
      details: { field: ['Недопустимое значение.'] },
    })
  })

  it('returns undefined for 204 responses', async () => {
    vi.stubGlobal('fetch', vi.fn<typeof fetch>().mockResolvedValue(new Response(null, { status: 204 })))

    await expect(apiRequest('/example/', { method: 'DELETE' })).resolves.toBeUndefined()
  })

  it('reports network failures as ApiError', async () => {
    vi.stubGlobal('fetch', vi.fn<typeof fetch>().mockRejectedValue(new TypeError('Failed to fetch')))

    await expect(apiRequest('/health/')).rejects.toMatchObject({
      status: 0,
      code: 'network_error',
    })
  })
})
