import { apiRequest, CSRF_COOKIE_NAME, readCookie } from './client'
import type { ApiSuccess } from './types'

export type UserRole = 'admin' | 'manager' | 'executor'

export interface User {
  id: number
  email: string
  full_name: string
  role: UserRole
  is_active: boolean
  telegram_id: number | null
  telegram_linked: boolean
  date_joined: string
}

export interface LoginPayload {
  email: string
  password: string
}

export async function ensureCsrfCookie(): Promise<void> {
  if (!readCookie(CSRF_COOKIE_NAME)) {
    await apiRequest<void>('/auth/csrf/')
  }
}

export function fetchCurrentUser(signal?: AbortSignal): Promise<ApiSuccess<User>> {
  return apiRequest<ApiSuccess<User>>('/auth/me/', { signal })
}

export function loginRequest(payload: LoginPayload): Promise<ApiSuccess<User>> {
  return apiRequest<ApiSuccess<User>>('/auth/login/', {
    method: 'POST',
    body: payload,
  })
}

export function logoutRequest(): Promise<void> {
  return apiRequest<void>('/auth/logout/', { method: 'POST' })
}
