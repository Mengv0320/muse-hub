import { t as i18nText } from '@/i18n'
export interface RoleFilterState {
  query: string
  role: string
  tag: string
}

const STORAGE_KEY = 'muse:role-gallery-filters'

const ROLE_CATEGORY_KEYS: Record<string, string> = {
  coordinator: "roles.0223", pm: "roles.0224", architect: "roles.0225", developer: "roles.0226", auditor: "roles.0227",
  qa: "roles.0228", ops: "roles.0229", researcher: "roles.0230", writer: "agents.0256", assistant: "roles.0231",
}

export function roleCategoryLabel(role: string): string {
  const key = ROLE_CATEGORY_KEYS[role]
  return key ? i18nText(key) : role || i18nText("agents.0257")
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
