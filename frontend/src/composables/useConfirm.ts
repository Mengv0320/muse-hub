import { reactive } from 'vue'

export interface ConfirmOptions {
  title?: string
  confirmText?: string
  cancelText?: string
  danger?: boolean
}

export const confirmState = reactive({
  open: false,
  title: '请确认操作',
  message: '',
  confirmText: '确定',
  cancelText: '取消',
  danger: false,
})

let pending: ((accepted: boolean) => void) | null = null

export function confirmDialog(message: string, options: ConfirmOptions = {}): Promise<boolean> {
  pending?.(false)
  confirmState.title = options.title ?? '请确认操作'
  confirmState.message = message
  confirmState.confirmText = options.confirmText ?? '确定'
  confirmState.cancelText = options.cancelText ?? '取消'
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
