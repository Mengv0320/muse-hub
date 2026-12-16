import { describe, expect, it } from 'vitest'
import {
  describeCron,
  describeInterval,
  describeJobSchedule,
  describeScheduleKey,
} from '@/components/tasks/cronReadable'

describe('cronReadable 中文可读解释', () => {
  it('常见 5 段 cron 输出可读中文', () => {
    expect(describeCron('* * * * *')).toBe('每分钟')
    expect(describeCron('*/30 * * * *')).toBe('每 30 分钟')
    expect(describeCron('0 9 * * *')).toBe('每天 09:00')
    expect(describeCron('30 8 * * 1-5')).toBe('工作日 08:30')
    expect(describeCron('0 8 * * 1')).toBe('每周一 08:00')
    expect(describeCron('15 10 1 * *')).toBe('每月 1 日 10:15')
    expect(describeCron('5 4 1 3 *')).toBe('每年 3 月 1 日 04:05')
  })

  it('无法识别的表达式保留原文，不误报', () => {
    expect(describeCron('*/5 1,2 * * *')).toBe('自定义排期（*/5 1,2 * * *）')
    expect(describeCron('')).toBe('未排期')
  })

  it('间隔与 schedule_key 解释正确', () => {
    expect(describeInterval(30)).toBe('每 30 秒')
    expect(describeInterval(300)).toBe('每 5 分钟')
    expect(describeInterval(7200)).toBe('每 2 小时')
    expect(describeScheduleKey('daily@09:00')).toBe('每天 09:00')
    expect(describeScheduleKey('runonce@2026-01-01T00:00:00')).toBe('单次')
    expect(describeScheduleKey('interval@60')).toBe('每 1 分钟')
    expect(describeScheduleKey('0 9 * * *')).toBe('每天 09:00')
  })

  it('describeJobSchedule 覆盖 daily / interval / once', () => {
    expect(describeJobSchedule({ schedule_type: 'daily', daily_time: '09:00', interval_seconds: null, next_run_at: null })).toBe('每天 09:00')
    expect(describeJobSchedule({ schedule_type: 'interval', daily_time: null, interval_seconds: 300, next_run_at: null })).toBe('每 5 分钟')
    expect(describeJobSchedule({ schedule_type: 'once', daily_time: null, interval_seconds: null, next_run_at: null })).toBe('单次')
  })
})
