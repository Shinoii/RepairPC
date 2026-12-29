import type { ApiErrorEnvelope, JsonValue } from './types'

export const API_BASE_URL = '/api/v1'
export const CSRF_COOKIE_NAME = 'csrftoken'
export const CSRF_HEADER_NAME = 'X-CSRFToken'

const SAFE_METHODS = new Set(['GET', 'HEAD', 'OPTIONS', 'TRACE'])

export interface ApiRequestOptions {
  method?: string
  body?: unknown
  headers?: HeadersInit
  signal?: AbortSignal
}

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: JsonValue

  constructor(message: string, status: number, code: string, details: JsonValue = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function isErrorEnvelope(value: unknown): value is ApiErrorEnvelope {
  if (!isRecord(value) || !isRecord(value.error)) {
    return false
  }
  return typeof value.error.code === 'string' && typeof value.error.message === 'string'
}

export function readCookie(name: string): string | null {
  const prefix = `${encodeURIComponent(name)}=`
  const cookie = document.cookie
    .split('; ')
    .find((item) => item.startsWith(prefix))

  if (!cookie) {
    return null
  }
  return decodeURIComponent(cookie.slice(prefix.length))
}

export async function apiRequest<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  const method = (options.method ?? 'GET').toUpperCase()
  const headers = new Headers(options.headers)
  const requestInit: RequestInit = {
    method,
    headers,
    credentials: 'include',
    signal: options.signal,
  }

  if (options.body !== undefined) {
    if (options.body instanceof FormData) {
      requestInit.body = options.body
    } else {
      if (!headers.has('Content-Type')) {
        headers.set('Content-Type', 'application/json')
      }
      requestInit.body = JSON.stringify(options.body)
    }
  }

  if (!SAFE_METHODS.has(method)) {
    const csrfToken = readCookie(CSRF_COOKIE_NAME)
    if (csrfToken) {
      headers.set(CSRF_HEADER_NAME, csrfToken)
    }
  }

  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${normalizedPath}`, requestInit)
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw error
    }
    throw new ApiError(
      'Нет соединения с сервером. Проверьте подключение и попробуйте снова.',
      0,
      'network_error',
    )
  }

  if (response.status === 204) {
    // 204 responses have no body; callers use this for delete/logout operations.
    return undefined as T
  }

  let payload: unknown = null
  try {
    payload = await response.json()
  } catch {
    if (response.ok) {
      throw new ApiError('Сервер вернул неожиданный ответ.', response.status, 'invalid_response')
    }
  }

  if (!response.ok) {
    if (isErrorEnvelope(payload)) {
      throw new ApiError(
        payload.error.message,
        response.status,
        payload.error.code,
        payload.error.details,
      )
    }
    throw new ApiError('Не удалось выполнить запрос.', response.status, 'unknown_error')
  }

  return payload as T
}
