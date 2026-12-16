import { t as i18nText } from '@/i18n'
import { ApiError } from '@/api/client'

/** Explain a failed fleet overview request without inventing a cause. */
export function describeFleetLoadFailure(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 401) return i18nText("agents.0869")
    if (err.status === 403) return i18nText("agents.0870")
    if (err.status === 404) return i18nText("agents.0871")
    if (/\u672a\u914d\u7f6e|\u672a\u542f\u7528|not configured/i.test(err.message)) return i18nText("agents.0872", { "0": err.message })
    if (err.message) return err.message
    return i18nText("agents.0873", { "0": err.status })
  }
  if (err instanceof TypeError) return i18nText("agents.0874")
  if (err instanceof Error && err.message) return err.message
  return i18nText("agents.0875")
}
