const COMPANY_TIMEZONE = import.meta.env.VITE_COMPANY_TIMEZONE || 'Europe/Moscow'

export function formatCompanyDateTime(isoDate: string): string {
  const date = new Date(isoDate)
  if (Number.isNaN(date.getTime())) {
    return isoDate
  }
  return new Intl.DateTimeFormat('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    timeZone: COMPANY_TIMEZONE,
  }).format(date)
}
