import { t as i18nText } from '@/i18n'
export interface RoleFilterState {
  query: string
  role: string
  tag: string
}

const STORAGE_KEY = 'muse:role-gallery-filters'

const ROLE_CATEGORY_LABELS: Record<string, string> = {
  coordinator: i18nText("roles.0223"), pm: i18nText("roles.0224"), architect: i18nText("roles.0225"), developer: i18nText("roles.0226"), auditor: i18nText("roles.0227"),
  qa: i18nText("roles.0228"), ops: i18nText("roles.0229"), researcher: i18nText("roles.0230"), writer: i18nText("agents.0256"), assistant: i18nText("roles.0231"),
}

export function roleCategoryLabel(role: string): string {
  return ROLE_CATEGORY_LABELS[role] || role || i18nText("agents.0257")
}

export function readRoleFilters(): RoleFilterState {
  try {
    const parsed = JSON.parse(sessionStorage.getItem(STORAGE_KEY) || '{}') as Partial<RoleFilterState>
    return {
      query: typeof parsed.query === 'string' ? parsed.query : '',
      role: typeof parsed.role === 'string' ? parsed.role : '',
      tag: typeof parsed.tag === 'string' ? parsed.tag : '',
    }
  } catch {
    return { query: '', role: '', tag: '' }
  }
}

export function writeRoleFilters(state: RoleFilterState): void {
  try {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(state))
  } catch {
    // 隐私模式下 sessionStorage 可能不可用，筛选仍保存在当前组件内。
  }
}
