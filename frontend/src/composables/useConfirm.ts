import { t as i18nText } from '@/i18n'
import { reactive } from 'vue'

export interface ConfirmOptions {
  title?: string
  confirmText?: string
  cancelText?: string
  danger?: boolean
}

export const confirmState = reactive({
  open: false,
  title: i18nText("common.0031"),
  message: '',
  confirmText: i18nText("common.0032"),
  cancelText: i18nText("agents.0048"),
  danger: false,
})

let pending: ((accepted: boolean) => void) | null = null

export function confirmDialog(message: string, options: ConfirmOptions = {}): Promise<boolean> {
  pending?.(false)
  confirmState.title = options.title ?? i18nText("common.0031")
  confirmState.message = message
  confirmState.confirmText = options.confirmText ?? i18nText("common.0032")
  confirmState.cancelText = options.cancelText ?? i18nText("agents.0048")
  confirmState.danger = options.danger ?? false
  confirmState.open = true
  return new Promise((resolve) => {
    pending = resolve
  })
}

export function resolveConfirm(accepted: boolean): void {
  if (!confirmState.open) return
  confirmState.open = false
  const resolve = pending
  pending = null
  resolve?.(accepted)
}
