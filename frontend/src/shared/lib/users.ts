import type { User, UserRole } from '@/shared/api/auth'

export const ROLE_LABELS: Record<UserRole, string> = {
  admin: 'Администратор',
  manager: 'Менеджер',
  executor: 'Исполнитель',
}

export const ROLE_OPTIONS: Array<{ value: UserRole; label: string }> = [
  { value: 'admin', label: ROLE_LABELS.admin },
  { value: 'manager', label: ROLE_LABELS.manager },
  { value: 'executor', label: ROLE_LABELS.executor },
]

export function getUserDisplayName(user: Pick<User, 'full_name' | 'email'>): string {
  return user.full_name.trim() || user.email
}
