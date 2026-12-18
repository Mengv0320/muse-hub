import { flushPromises, shallowMount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { cloudLoginApi } from '@/api/cloud-login'
import CloudLoginModal from '@/components/vm/CloudLoginModal.vue'

const agent = { id: 7, handle: 'muse1', display_name: 'Muse' }

describe('CloudLoginModal startUrl', () => {
  afterEach(() => vi.restoreAllMocks())

  it('passes startUrl to cloudLoginApi.start', async () => {
    const start = vi.spyOn(cloudLoginApi, 'start').mockResolvedValue({ active: true, status: 'starting' } as never)
    vi.spyOn(cloudLoginApi, 'status').mockResolvedValue({ active: true, status: 'starting' } as never)
    shallowMount(CloudLoginModal, {
      props: { agent: agent as never, mode: 'browse', startUrl: 'https://agent.meta.ai/connect/browser-credentials#x' },
    })
    await flushPromises()
    expect(start).toHaveBeenCalledWith(7, 'browse', false, 'https://agent.meta.ai/connect/browser-credentials#x')
  })

  it('restarts when startUrl changes', async () => {
    const start = vi.spyOn(cloudLoginApi, 'start').mockResolvedValue({ active: true, status: 'starting' } as never)
    vi.spyOn(cloudLoginApi, 'status').mockResolvedValue({ active: true, status: 'starting' } as never)
    const wrapper = shallowMount(CloudLoginModal, {
      props: { agent: agent as never, mode: 'browse', startUrl: 'https://one.example/x' },
    })
    await flushPromises()
    await wrapper.setProps({ startUrl: 'https://two.example/y' })
    await flushPromises()
    expect(start).toHaveBeenLastCalledWith(7, 'browse', false, 'https://two.example/y')
  })
})
