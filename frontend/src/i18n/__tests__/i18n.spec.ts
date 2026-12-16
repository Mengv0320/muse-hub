import { computed } from 'vue'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import zhCN from '../locales/zh-CN'
import enUS from '../locales/en-US'
import { locale, setLocale, t, toggleLocale } from '../index'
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
    expect(translateApiMessage('用户名或密码错误')).toBe('Invalid username or password')
    expect(translateApiMessage('对方当前不可用，无法转派')).toContain('unavailable')
    expect(translateApiMessage('权限不足')).toBe('Permission denied')
    expect(translateApiMessage('记录不存在')).toBe('Not found')
  })
})
