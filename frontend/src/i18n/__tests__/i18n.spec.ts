import { computed } from 'vue'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import zhCN from '../locales/zh-CN'
import enUS from '../locales/en-US'
import { locale, localizeBackendText, setLocale, t, toggleLocale } from '../index'
import { translateApiMessage } from '@/api/client'

const han = /[\u4e00-\u9fff]/

describe('i18n', () => {
  beforeEach(() => setLocale('zh-CN'))
  afterEach(() => setLocale('zh-CN'))

  it('keeps the zh-CN and en-US key sets identical with no empty values', () => {
    expect(Object.keys(enUS).sort()).toEqual(Object.keys(zhCN).sort())
    expect(Object.values(zhCN).every((value) => typeof value === 'string' && value.trim().length > 0)).toBe(true)
    expect(Object.values(enUS).every((value) => typeof value === 'string' && value.trim().length > 0)).toBe(true)
  })

  it('contains no Chinese characters in the en-US dictionary', () => {
    expect(Object.values(enUS).filter((value) => han.test(value))).toEqual([])
  })

  it('interpolates params and reacts when the locale switches', () => {
    const message = computed(() => t('common.10302', { count: 3 }))
    expect(message.value).toBe('· 3 台离线')
    setLocale('en-US')
    expect(message.value).toBe('· 3 offline')
    expect(document.documentElement.lang).toBe('en-US')
    expect(locale.value).toBe('en-US')
  })

  it('toggles between Chinese and English and persists the selection', () => {
    toggleLocale()
    expect(locale.value).toBe('en-US')
    expect(localStorage.getItem('muse-locale')).toBe('en-US')
    toggleLocale()
    expect(locale.value).toBe('zh-CN')
  })

  it('falls back common backend Chinese errors to natural English in en-US mode', () => {
    setLocale('en-US')
    expect(document.title).toContain('Multi-Agent Workspace')
    expect(translateApiMessage('用户名或密码错误')).toBe('Invalid username or password')
    expect(translateApiMessage('对方当前不可用，无法转派')).toContain('unavailable')
    expect(translateApiMessage('权限不足')).toBe('Permission denied')
    expect(translateApiMessage('记录不存在')).toBe('Resource not found')
    expect(translateApiMessage('登录请求过于频繁')).toContain('Too many requests')
    expect(localizeBackendText('排队中（第 2 位）')).toBe('Queued (#2)')
    expect(localizeBackendText('等待人工审批')).toBe('Awaiting approval')
    expect(localizeBackendText('Muse1 登录已失效')).toBe('Muse1 session expired')
    expect(localizeBackendText('@as1 运行疑似卡住')).toBe('@as1 appears stalled')
    expect(localizeBackendText('定时任务「巡检」执行失败')).toBe('Job "巡检" failed')
    expect(localizeBackendText('LLM Base URL 不能包含控制字符')).toBe('LLM Base URL cannot contain control characters')
    expect(localizeBackendText('LLM Base URL 只支持 http:// 或 https://')).toBe('LLM Base URL must start with http:// or https://')
    expect(localizeBackendText('请填写 LLM Base URL')).toBe('Please enter an LLM Base URL')
    expect(localizeBackendText('未配置 API Base URL')).toBe('API Base URL is not configured')
    expect(localizeBackendText('API Key 无效或余额不足 (HTTP 401)')).toBe('Invalid API key or insufficient balance (HTTP 401)')
    expect(localizeBackendText('上游触发限流 (HTTP 429)')).toBe('Upstream rate limit reached (HTTP 429)')
    expect(localizeBackendText('上游服务错误 (HTTP 503)')).toBe('Upstream service error (HTTP 503)')
    expect(localizeBackendText('上游请求失败 (HTTP 400)')).toBe('Upstream request failed (HTTP 400)')
    expect(localizeBackendText('连接超时，请检查 Base URL 或网络')).toBe('Connection timed out — check Base URL or network')
    expect(localizeBackendText('连接失败，请检查 Base URL 或网络')).toBe('Connection failed — check Base URL or network')
    setLocale('zh-CN')
    expect(localizeBackendText('等待人工审批')).toBe('等待人工审批')
  })
})
