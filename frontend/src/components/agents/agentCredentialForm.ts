import { t as i18nText } from '@/i18n'
import { computed, type Ref } from 'vue'

/** Strip newlines/tabs and surrounding whitespace picked up when pasting a Cookie. */
export function cleanCookie(raw: string): string {
  return raw.replace(/[\r\n\t]+/g, '').replace(/\s{2,}/g, ' ').trim()
}

/** Accept only absolute http(s):// or socks5:// URLs; an empty string means not set (valid). */
export function isValidProxyUrl(raw: string): boolean {
  const value = raw.trim()
  if (!value) return true
  try {
    const url = new URL(value)
    return ['http:', 'https:', 'socks5:'].includes(url.protocol) && !!url.hostname
  } catch {
    return false
  }
}

export function useAgentCredentialForm(cookie: Ref<string>, proxy: Ref<string>) {
  function onCookiePaste(event: ClipboardEvent): void {
    const text = event.clipboardData?.getData('text')
    if (!text) return
    event.preventDefault()
    cookie.value = cleanCookie(text)
  }
  const proxyError = computed(() => {
    const raw = proxy.value.trim()
    if (!raw) return ''
    return isValidProxyUrl(raw) ? '' : i18nText("agents.0868")
  })
  return { onCookiePaste, proxyError }
}
