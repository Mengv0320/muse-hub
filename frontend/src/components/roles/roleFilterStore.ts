export interface RoleFilterState {
  query: string
  role: string
  tag: string
}

const STORAGE_KEY = 'muse:role-gallery-filters'

const ROLE_CATEGORY_LABELS: Record<string, string> = {
  coordinator: '统筹', pm: '产品', architect: '架构', developer: '研发', auditor: '审查',
  qa: '测试', ops: '运维', researcher: '调研', writer: '文档', assistant: '助理',
}

export function roleCategoryLabel(role: string): string {
  return ROLE_CATEGORY_LABELS[role] || role || '其他'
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
