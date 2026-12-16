export function failText(err: unknown, fallback: string): string {
  return err instanceof Error && err.message ? err.message : fallback
}

export function parentOf(path: string): string {
  const index = path.lastIndexOf('/')
  return index > 0 ? path.slice(0, index) : ''
}

export function validName(name: string): boolean {
  return Boolean(name) && !name.includes('/') && !name.includes('\\') && name !== '.' && name !== '..' && !name.startsWith('.')
}

export function toSubdir(path: string, root: string): string {
  const clean = String(path || '').replace(/^\/+/, '')
  const stripped = clean.startsWith('workspace/') ? clean.slice('workspace/'.length) : clean
  return stripped || root
}

export interface FileBreadcrumb {
  name: string
  path: string
  last: boolean
}

export function breadcrumbState(dir: string): { shown: FileBreadcrumb[]; hidden: Array<{ name: string; path: string }> } {
  const crumbs = dir.split('/').filter(Boolean).map((name, index, all) => ({
    name,
    path: all.slice(0, index + 1).join('/'),
  }))
  if (crumbs.length <= 4) {
    return { shown: crumbs.map((crumb, index) => ({ ...crumb, last: index === crumbs.length - 1 })), hidden: [] }
  }
  return {
    shown: [{ ...crumbs[0], last: false }, { ...crumbs[crumbs.length - 1], last: true }],
    hidden: crumbs.slice(1, -1),
  }
}
