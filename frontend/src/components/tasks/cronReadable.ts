import { t as i18nText } from '@/i18n'
import type { ScheduledJobOut } from '@/types/tasks'

function weekdayNames(): string[] {
  return [i18nText("tasks.0373"), i18nText("tasks.0374"), i18nText("tasks.0375"), i18nText("tasks.0376"), i18nText("tasks.0377"), i18nText("tasks.0378"), i18nText("tasks.0379")]
}

/** Convert common five-field cron expressions to readable English; leave unknown expressions unchanged. */
export function describeCron(expression: string): string {
  const expr = expression.trim()
  const parts = expr.split(/\s+/)
  if (parts.length !== 5) return expr ? i18nText("tasks.0380", { "0": expr }) : i18nText("tasks.0046")
  const [minute, hour, day, month, weekday] = parts
  if (minute === '*' && hour === '*' && day === '*' && month === '*' && weekday === '*') return i18nText("tasks.0381")
  const step = /^\*\/(\d+)$/.exec(minute)
  if (step && hour === '*' && day === '*' && month === '*' && weekday === '*') return i18nText("tasks.0382", { "0": step[1] })
  if (/^\d+$/.test(minute) && hour === '*' && day === '*' && month === '*' && weekday === '*') {
    return Number(minute) === 0 ? i18nText("tasks.0383") : i18nText("tasks.0384", { "0": Number(minute) })
  }
  if (!/^\d+$/.test(minute) || !/^\d+$/.test(hour)) return i18nText("tasks.0380", { "0": expr })
  const time = `${hour.padStart(2, '0')}:${minute.padStart(2, '0')}`
  if (day === '*' && month === '*' && weekday === '*') return i18nText("tasks.0385", { "0": time })
  if (day === '*' && month === '*' && (weekday === '1-5' || weekday.toUpperCase() === 'MON-FRI')) return i18nText("tasks.0386", { "0": time })
  if (day === '*' && month === '*' && /^[0-6]$/.test(weekday)) return i18nText("tasks.0387", { "0": weekdayNames()[Number(weekday)], "1": time })
  if (/^\d+$/.test(day) && month === '*' && weekday === '*') return i18nText("tasks.0388", { "0": Number(day), "1": time })
  if (/^\d+$/.test(day) && /^\d+$/.test(month) && weekday === '*') return i18nText("tasks.0389", { "0": Number(month), "1": Number(day), "2": time })
  return i18nText("tasks.0380", { "0": expr })
}

export function describeInterval(seconds: number | null | undefined): string {
  const value = Math.max(0, Number(seconds) || 0)
  if (!value) return i18nText("tasks.0390")
  if (value < 60) return i18nText("tasks.0391", { "0": value })
  if (value % 3600 === 0) return i18nText("tasks.0392", { "0": value / 3600 })
  if (value % 60 === 0) return i18nText("tasks.0382", { "0": value / 60 })
  return i18nText("tasks.0391", { "0": value })
}

/** Convert Meta native task schedule_key (e.g. daily@09:00 / runonce@...) to readable English. */
export function describeScheduleKey(key: string): string {
  const value = (key || '').trim()
  if (!value) return i18nText("tasks.0046")
  const lower = value.toLowerCase()
  if (lower.startsWith('runonce')) return i18nText("tasks.0393")
  if (lower.startsWith('daily@')) return i18nText("tasks.0385", { "0": value.slice(6) })
  if (lower.startsWith('interval@')) return describeInterval(Number(value.slice(9)))
  return value.split(/\s+/).length === 5 ? describeCron(value) : value
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export function describeJobSchedule(
  job: Pick<ScheduledJobOut, 'schedule_type' | 'daily_time' | 'interval_seconds' | 'next_run_at'>,
): string {
  if (job.schedule_type === 'daily') return i18nText("tasks.0385", { "0": job.daily_time || '--:--' })
  if (job.schedule_type === 'interval') return describeInterval(job.interval_seconds)
  return job.next_run_at ? i18nText("tasks.0394", { "0": formatDateTime(job.next_run_at) }) : i18nText("tasks.0393")
}
