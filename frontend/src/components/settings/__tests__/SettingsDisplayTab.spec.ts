import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import SettingsDisplayTab from '@/components/settings/SettingsDisplayTab.vue'
import { setAvatarMotion } from '@/composables/useAvatarMotion'

describe('SettingsDisplayTab', () => {
  beforeEach(() => setAvatarMotion(true))

  it('persists the avatar motion switch to localStorage', async () => {
    const wrapper = mount(SettingsDisplayTab)
    const toggle = wrapper.get('[data-testid="avatar-motion-toggle"]')
    await toggle.setValue(false)
    expect(localStorage.getItem('muse-avatar-motion')).toBe('0')
    expect((toggle.element as HTMLInputElement).checked).toBe(false)
  })

  it('reflects the module-level setting', async () => {
    setAvatarMotion(false)
    const wrapper = mount(SettingsDisplayTab)
    expect((wrapper.get('[data-testid="avatar-motion-toggle"]').element as HTMLInputElement).checked).toBe(false)
  })
})
