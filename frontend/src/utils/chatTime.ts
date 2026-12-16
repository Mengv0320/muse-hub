import { t as i18nText } from '@/i18n'
/** Parse backend UTC ISO timestamps safely into local Date objects. */
export function parseUtcIso(iso: string): Date | null {
  if (!iso) return null
  const normalized = !/[zZ]|[+-]\d{2}:?\d{2}$/.test(iso) ? `${iso}Z` : iso
  const d = new Date(normalized)
  return Number.isNaN(d.getTime()) ? null : d
}

export function formatChatTime(iso: string): string {
  const d = parseUtcIso(iso)
  if (!d) return ''
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

export function localDayKey(iso: string): string {
  const d = parseUtcIso(iso)
  if (!d) return ''
  return `${d.getFullYear()}-${d.getMonth() + 1}-${d.getDate()}`
}

export function formatDateDivider(iso: string): string {
  const d = parseUtcIso(iso)
  if (!d) return ''
  const now = new Date()
  const todayKey = `${now.getFullYear()}-${now.getMonth() + 1}-${now.getDate()}`
  const yest = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 1)
  const yestKey = `${yest.getFullYear()}-${yest.getMonth() + 1}-${yest.getDate()}`
  const key = `${d.getFullYear()}-${d.getMonth() + 1}-${d.getDate()}`
  if (key === todayKey) return i18nText("common.10459")
  if (key === yestKey) return i18nText("common.10460")
  if (d.getFullYear() === now.getFullYear()) return i18nText("common.10461", { "0": d.getMonth() + 1, "1": d.getDate() })
  return i18nText("common.10462", { "0": d.getFullYear(), "1": d.getMonth() + 1, "2": d.getDate() })
}
