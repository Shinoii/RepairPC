import { apiRequest } from './client'
import type { User, UserRole } from './auth'
import type { ApiListResponse, ApiSuccess } from './types'

export interface UserListParams {
  page: number
  pageSize: number
  search?: string
  role?: UserRole
  isActive?: boolean
  ordering?: string
}

export interface UserCreatePayload {
  email: string
  full_name: string
  role: UserRole
  password: string
}

export interface UserUpdatePayload {
  full_name?: string
  role?: UserRole
  is_active?: boolean
}

export interface TelegramInvite {
  invite_url: string
  expires_at: string
}

function buildQuery(params: UserListParams): string {
  const query = new URLSearchParams()
  query.set('page', String(params.page))
  query.set('page_size', String(params.pageSize))
  if (params.search) {
    query.set('search', params.search)
  }
  if (params.role) {
    query.set('role', params.role)
  }
  if (params.isActive !== undefined) {
    query.set('is_active', String(params.isActive))
  }
  if (params.ordering) {
    query.set('ordering', params.ordering)
  }
  return query.toString()
}

export function fetchUsers(
  params: UserListParams,
  signal?: AbortSignal,
): Promise<ApiListResponse<User>> {
  return apiRequest<ApiListResponse<User>>(`/users/?${buildQuery(params)}`, { signal })
}

export function createUser(payload: UserCreatePayload): Promise<ApiSuccess<User>> {
  return apiRequest<ApiSuccess<User>>('/users/', { method: 'POST', body: payload })
}

export function updateUser(id: number, payload: UserUpdatePayload): Promise<ApiSuccess<User>> {
  return apiRequest<ApiSuccess<User>>(`/users/${id}/`, { method: 'PATCH', body: payload })
}

export function createTelegramInvite(id: number): Promise<ApiSuccess<TelegramInvite>> {
  return apiRequest<ApiSuccess<TelegramInvite>>(`/users/${id}/telegram-invite/`, {
    method: 'POST',
  })
}

export function unlinkTelegram(id: number): Promise<void> {
  return apiRequest<void>(`/users/${id}/telegram-link/`, { method: 'DELETE' })
}
