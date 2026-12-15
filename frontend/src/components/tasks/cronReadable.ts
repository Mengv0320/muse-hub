import type { ScheduledJobOut } from '@/types/tasks'

const WEEKDAY_NAMES = ['日', '一', '二', '三', '四', '五', '六']

/** 常见 5 段 cron → 可读中文；无法识别的表达式保留原样。 */
export function describeCron(expression: string): string {
  const expr = expression.trim()
  const parts = expr.split(/\s+/)
  if (parts.length !== 5) return expr ? `自定义排期（${expr}）` : '未排期'
  const [minute, hour, day, month, weekday] = parts
  if (minute === '*' && hour === '*' && day === '*' && month === '*' && weekday === '*') return '每分钟'
  const step = /^\*\/(\d+)$/.exec(minute)
  if (step && hour === '*' && day === '*' && month === '*' && weekday === '*') return `每 ${step[1]} 分钟`
  if (/^\d+$/.test(minute) && hour === '*' && day === '*' && month === '*' && weekday === '*') {
    return Number(minute) === 0 ? '每小时整点' : `每小时第 ${Number(minute)} 分`
  }
  if (!/^\d+$/.test(minute) || !/^\d+$/.test(hour)) return `自定义排期（${expr}）`
  const time = `${hour.padStart(2, '0')}:${minute.padStart(2, '0')}`
  if (day === '*' && month === '*' && weekday === '*') return `每天 ${time}`
  if (day === '*' && month === '*' && (weekday === '1-5' || weekday.toUpperCase() === 'MON-FRI')) return `工作日 ${time}`
  if (day === '*' && month === '*' && /^[0-6]$/.test(weekday)) return `每周${WEEKDAY_NAMES[Number(weekday)]} ${time}`
  if (/^\d+$/.test(day) && month === '*' && weekday === '*') return `每月 ${Number(day)} 日 ${time}`
  if (/^\d+$/.test(day) && /^\d+$/.test(month) && weekday === '*') return `每年 ${Number(month)} 月 ${Number(day)} 日 ${time}`
  return `自定义排期（${expr}）`
}

export function describeInterval(seconds: number | null | undefined): string {
  const value = Math.max(0, Number(seconds) || 0)
  if (!value) return '自定义间隔'
  if (value < 60) return `每 ${value} 秒`
  if (value % 3600 === 0) return `每 ${value / 3600} 小时`
  if (value % 60 === 0) return `每 ${value / 60} 分钟`
  return `每 ${value} 秒`
}

/** Meta 原生任务的 schedule_key（如 daily@09:00 / runonce@...）→ 可读中文。 */
export function describeScheduleKey(key: string): string {
  const value = (key || '').trim()
  if (!value) return '未排期'
  const lower = value.toLowerCase()
  if (lower.startsWith('runonce')) return '单次'
  if (lower.startsWith('daily@')) return `每天 ${value.slice(6)}`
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
  if (job.schedule_type === 'daily') return `每天 ${job.daily_time || '--:--'}`
  if (job.schedule_type === 'interval') return describeInterval(job.interval_seconds)
  return job.next_run_at ? `单次 · 下次 ${formatDateTime(job.next_run_at)}` : '单次'
}
