export function resolveSafeRedirect(value: unknown): string | null {
  if (typeof value !== 'string') {
    return null
  }
  if (!value.startsWith('/') || value.startsWith('//')) {
    return null
  }
  if (value === '/login' || value.startsWith('/login?') || value.startsWith('/login/')) {
    return null
  }
  return value
}
