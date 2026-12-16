import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import MuseEcosystemPanel from '@/components/agents/MuseEcosystemPanel.vue'

const api = vi.hoisted(() => ({ ecosystemOverview: vi.fn() }))

vi.mock('@/api/museExtensions', () => ({ museExtensionsApi: api }))

const overview = {
  identity: { name: '1211', creature: 'coordinator', vibe: 'Warm and friendly', tagline: 'lead', updated_ms: 1, description: '团队统领', avatar: { image_exists: true, video_exists: true } },
  wallet: { payment_methods: [{ display_name: 'Stripe Link' }] },
  announcements: null,
  onboarding_state: { bootstrap_mode: false, questions: [] },
  onboarding_questions: { questions: [{ id: 'busy', question: 'Are you busy?' }] },
  onboarding_tasks: { tasks: [{ id: 'inbox_triage', title: 'Triage your inbox' }] },
  onboarding_variants: { variants: ['a', 'b'] },
  onboarding_identity: { assistant_names: ['Phoenix'], vibes: ['Warm'], avatar_count: 2 },
  feed_prompt: { prompt: { free_text: 'Make me a feed', enabled: true } },
  errors: {},
}

async function mountPanel() {
  const wrapper = mount(MuseEcosystemPanel, { props: { agentId: 7 } })
  await flushPromises()
  return wrapper
}

describe('MuseEcosystemPanel', () => {
  beforeEach(() => vi.clearAllMocks())

  it('加载并展示账号身份、引导与信息流提示词', async () => {
    api.ecosystemOverview.mockResolvedValue(overview)
    const wrapper = await mountPanel()
    expect(api.ecosystemOverview).toHaveBeenCalledWith(7)
    expect(wrapper.text()).toContain('1211')
    expect(wrapper.text()).toContain('Stripe Link')
    expect(wrapper.text()).toContain('Triage your inbox')
    expect(wrapper.text()).toContain('Make me a feed')
  })

  it('加载失败显示错误原文', async () => {
    api.ecosystemOverview.mockRejectedValue(new Error('生态接口 500'))
    const wrapper = await mountPanel()
    expect(wrapper.text()).toContain('生态接口 500')
  })

  it('部分分区错误不挡住其他内容', async () => {
    api.ecosystemOverview.mockResolvedValue({ ...overview, wallet: {}, errors: { wallet: 'Muse 拒绝了该操作（403 门控）' } })
    const wrapper = await mountPanel()
    expect(wrapper.text()).toContain('403')
    expect(wrapper.text()).toContain('1211')
  })
})
