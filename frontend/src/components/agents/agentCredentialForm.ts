import { computed, type Ref } from 'vue'

/** 去掉 Cookie 粘贴时混入的换行/制表符与首尾空白。 */
export function cleanCookie(raw: string): string {
  return raw.replace(/[\r\n\t]+/g, '').replace(/\s{2,}/g, ' ').trim()
}

/** 只接受 http(s):// 或 socks5:// 的绝对地址；空串视为未填写（合法）。 */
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
    return isValidProxyUrl(raw) ? '' : '代理地址格式不正确：需以 http:// 或 https:// 开头（如 http://127.0.0.1:7897）'
  })
  return { onCookiePaste, proxyError }
}
