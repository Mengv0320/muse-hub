import { t as i18nText } from '@/i18n'
import type { AgentMuseQuotaOut } from '@/types/muse'

export interface QuotaLevel {
  text: string
  badge: string
  bar: string
}

export function quotaPercent(quota: AgentMuseQuotaOut | null | undefined): number | null {
  const used = quota?.percent_used
  return typeof used === 'number' ? used : null
}

export function remainingPercent(quota: AgentMuseQuotaOut | null | undefined): number | null {
  const used = quotaPercent(quota)
  return used === null ? null : Math.max(0, Math.round((100 - used) * 10) / 10)
}

export function quotaLevel(percent: number | null): QuotaLevel {
  if (percent === null) return { text: i18nText("agents.0831"), badge: 'bg-[#F2F3F5] text-[#646A73]', bar: 'bg-[#C9CDD4]' }
  if (percent >= 90) return { text: i18nText("agents.0212"), badge: 'bg-[#FEECEB] text-[#CF1322]', bar: 'bg-[#F54A45]' }
  if (percent >= 70) return { text: i18nText("agents.0213"), badge: 'bg-[#FFF0DB] text-[#D46B08]', bar: 'bg-[#FF8800]' }
  return { text: i18nText("common.10463"), badge: 'bg-[#E8F8E5] text-[#237804]', bar: 'bg-[#00B96B]' }
}

export function formatTokenAmount(value: number | null | undefined): string {
  if (typeof value !== 'number') return '—'
  if (value >= 100_000_000) return i18nText("common.10464", { "0": Number((value / 100_000_000).toFixed(2)) })
  if (value >= 10_000) return i18nText("common.10465", { "0": Number((value / 10_000).toFixed(1)) })
  return value.toLocaleString('zh-CN')
}

export function formatResetDate(timestamp: number | null | undefined): string {
  if (typeof timestamp !== 'number') return '—'
  const date = new Date(timestamp * 1000)
  return i18nText("common.10461", { "0": date.getMonth() + 1, "1": date.getDate() })
}

export function formatResetCountdown(timestamp: number | null | undefined): string {
  if (typeof timestamp !== 'number') return ''
  const diff = timestamp * 1000 - Date.now()
  if (diff <= 0) return i18nText("common.10466")
  const days = Math.floor(diff / 86_400_000)
  const hours = Math.floor((diff % 86_400_000) / 3_600_000)
  const minutes = Math.floor((diff % 3_600_000) / 60_000)
  if (days > 0) return i18nText("common.10467", { "0": days, "1": hours })
  if (hours > 0) return i18nText("common.10468", { "0": hours, "1": minutes })
  return i18nText("common.10469", { "0": minutes })
}

export function quotaStatusLabel(status: string | null | undefined): string {
  const labels: Record<string, string> = { SUFFICIENT: i18nText("common.10463"), EXHAUSTED: i18nText("common.10470"), LIMITED: i18nText("common.10471"), METERED: i18nText("common.10472") }
  return status ? labels[status] || status : '—'
}
