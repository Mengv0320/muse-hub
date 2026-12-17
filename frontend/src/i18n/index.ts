/// <reference types="vite/client" />

import { ref } from 'vue'
import zhCN, { type MessageKey } from './locales/zh-CN'
import enUS from './locales/en-US'
import { localizeBackendTextFor } from './backendText'

export type Locale = 'zh-CN' | 'en-US'
export type LocalePreference = 'auto' | Locale

const STORAGE_KEY = 'muse-locale'
const messages: Record<Locale, Record<MessageKey, string>> = {
  'zh-CN': zhCN,
  'en-US': enUS,
}

export function detectLocale(): Locale {
  if (import.meta.env.MODE === 'test') return 'zh-CN'
  const saved = typeof localStorage === 'undefined' ? null : localStorage.getItem(STORAGE_KEY)
  if (saved === 'zh-CN' || saved === 'en-US') return saved
  const language = typeof navigator === 'undefined' ? '' : navigator.language || ''
  return language.toLowerCase().startsWith('zh') ? 'zh-CN' : 'en-US'
}

function readPreference(): LocalePreference {
  const saved = typeof localStorage === 'undefined' ? null : localStorage.getItem(STORAGE_KEY)
  return saved === 'auto' || saved === 'zh-CN' || saved === 'en-US' ? saved : 'auto'
}

function applyDocumentLang(value: Locale): void {
  if (typeof document === 'undefined') return
  document.documentElement.lang = value
  document.title = value === 'en-US'
    ? 'Muse Hub \u2014 Multi-Agent Workspace'
    : 'Muse Hub \u00b7 \u591a\u667a\u80fd\u4f53\u534f\u540c\u5de5\u4f5c\u53f0'
}

export const localePref = ref<LocalePreference>(readPreference())
export const locale = ref<Locale>(localePref.value === 'auto' ? detectLocale() : localePref.value)
applyDocumentLang(locale.value)

export function setLocale(preference: LocalePreference): void {
  localePref.value = preference
  locale.value = preference === 'auto' ? detectLocale() : preference
  try {
    localStorage.setItem(STORAGE_KEY, preference)
  } catch {
    // Storage may be unavailable in private or embedded contexts.
  }
  applyDocumentLang(locale.value)
}

export function toggleLocale(): void {
  setLocale(locale.value === 'zh-CN' ? 'en-US' : 'zh-CN')
}

export function t(key: MessageKey | (string & {}), params?: Record<string, string | number>): string {
  const current = messages[locale.value] as Record<string, string>
  const template = current[key] ?? zhCN[key as MessageKey] ?? key
  if (!params) return template
  return template.replace(/\{(\w+)\}/g, (match: string, name: string) =>
    name in params ? String(params[name]) : match,
  )
}

export function localizeBackendText(text: string): string {
  return localizeBackendTextFor(text, locale.value)
}

export function useI18n(): {
  locale: typeof locale
  localePref: typeof localePref
  setLocale: typeof setLocale
  toggleLocale: typeof toggleLocale
  t: typeof t
} {
  return { locale, localePref, setLocale, toggleLocale, t }
}

declare module '@vue/runtime-core' {
  interface ComponentCustomProperties {
    $t: (key: string, params?: Record<string, string | number>) => string
  }
}
