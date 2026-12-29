import { ApiError } from './client'

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

export function getFieldErrors(error: unknown): Record<string, string> {
  if (!(error instanceof ApiError) || !isRecord(error.details)) {
    return {}
  }

  const fieldErrors: Record<string, string> = {}
  for (const [field, value] of Object.entries(error.details)) {
    if (typeof value === 'string') {
      fieldErrors[field] = value
      continue
    }
    if (Array.isArray(value)) {
      const messages = value.filter((item): item is string => typeof item === 'string')
      if (messages.length > 0) {
        fieldErrors[field] = messages.join(' ')
      }
    }
  }
  return fieldErrors
}

export function getErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    return error.message
  }
  if (error instanceof Error && error.message) {
    return error.message
  }
  return fallback
}
