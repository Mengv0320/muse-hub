import { describe, expect, it } from 'vitest'
import { breadcrumbState } from '@/components/vm/vmFileUtils'

describe('breadcrumbState', () => {
  it('keeps every crumb and marks the last one for short paths', () => {
    const state = breadcrumbState('your_files/a/b')

    expect(state.shown.map((crumb) => crumb.name)).toEqual(['your_files', 'a', 'b'])
    expect(state.shown.map((crumb) => crumb.last)).toEqual([false, false, true])
    expect(state.hidden).toEqual([])
  })

  it('collapses the middle crumbs for deep paths', () => {
    const state = breadcrumbState('your_files/a/b/c/d/e')

    expect(state.shown.map((crumb) => crumb.name)).toEqual(['your_files', 'e'])
    expect(state.shown.map((crumb) => crumb.path)).toEqual(['your_files', 'your_files/a/b/c/d/e'])
    expect(state.hidden.map((crumb) => crumb.name)).toEqual(['a', 'b', 'c', 'd'])
  })

  it('returns empty state for the root', () => {
    expect(breadcrumbState('')).toEqual({ shown: [], hidden: [] })
  })
})
