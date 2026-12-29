import { apiRequest } from './client'
import type { ApiSuccess } from './types'

export interface HealthStatus {
  status: 'ok'
}

export function fetchHealth(signal?: AbortSignal): Promise<ApiSuccess<HealthStatus>> {
  return apiRequest<ApiSuccess<HealthStatus>>('/health/', { signal })
}
