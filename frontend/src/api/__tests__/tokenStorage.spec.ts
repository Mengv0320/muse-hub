import { beforeEach, describe, expect, it } from 'vitest'
import { getStoredToken, setStoredToken } from '@/api/client'

describe('access token storage', () => {
  beforeEach(() => {
    sessionStorage.clear()
    localStorage.clear()
  })

  it('stores a new token in sessionStorage only', () => {
    setStoredToken('token-1')
    expect(sessionStorage.getItem('muse_access_token')).toBe('token-1')
    expect(localStorage.getItem('muse_access_token')).toBeNull()
  })

  it('migrates a legacy localStorage token to sessionStorage', () => {
    localStorage.setItem('muse_access_token', 'legacy-token')
    expect(getStoredToken()).toBe('legacy-token')
    expect(sessionStorage.getItem('muse_access_token')).toBe('legacy-token')
    expect(localStorage.getItem('muse_access_token')).toBeNull()
  })

  it('clears both storage locations on logout', () => {
    sessionStorage.setItem('muse_access_token', 'token-2')
    localStorage.setItem('muse_access_token', 'token-2')
    setStoredToken('')
    expect(sessionStorage.getItem('muse_access_token')).toBeNull()
    expect(localStorage.getItem('muse_access_token')).toBeNull()
  })
})
