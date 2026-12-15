import { ApiError } from '@/api/client'

/** Explain a failed fleet overview request without inventing a cause. */
export function describeFleetLoadFailure(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 401) return '登录已失效，请重新登录后再试'
    if (err.status === 403) return '当前账号没有总控权限'
    if (err.status === 404) return '当前后端未提供总控接口'
    if (/未配置|未启用|not configured/i.test(err.message)) return `总控未配置：${err.message}`
    if (err.message) return err.message
    return `读取失败（${err.status}）`
  }
  if (err instanceof TypeError) return '无法连接 Muse 服务，请检查网络'
  if (err instanceof Error && err.message) return err.message
  return '读取总控面板失败，请稍后重试'
}
