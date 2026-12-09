/**
 * Display formatting. The API sends ISO dates (UTC for timestamps) and plain numbers;
 * the screen shows Indian formats in IST.
 */

const TIME_ZONE = 'Asia/Kolkata'

const dateFormat = new Intl.DateTimeFormat('en-IN', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
  timeZone: TIME_ZONE,
})

const dateTimeFormat = new Intl.DateTimeFormat('en-IN', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  timeZone: TIME_ZONE,
})

const inrFormat = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 0,
})

/** "2026-12-07" or an ISO timestamp -> "07 Dec 2026". Empty input -> "—". */
export function formatDate(value: string | null | undefined): string {
  if (!value) return '—'
  // A bare date has no time zone; pin it to midday UTC so it never shifts a day in IST.
  const date = value.length === 10 ? new Date(`${value}T12:00:00Z`) : new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : dateFormat.format(date)
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : dateTimeFormat.format(date)
}

/** 4500000 or "4500000.00" -> "₹45,00,000". */
export function formatINR(value: number | string | null | undefined): string {
  if (value === null || value === undefined || value === '') return '—'
  const amount = typeof value === 'string' ? Number(value) : value
  return Number.isNaN(amount) ? '—' : inrFormat.format(amount)
}

/** "UNDER_CONSTRUCTION" (or "under_construction") -> "Under construction". */
export function humanize(value: string | null | undefined): string {
  if (!value) return '—'
  const text = value.replace(/_/g, ' ').toLowerCase()
  return text.charAt(0).toUpperCase() + text.slice(1)
}
