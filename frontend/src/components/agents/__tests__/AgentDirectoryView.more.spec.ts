import { describe, expect, it } from 'vitest'
import { shallowMount } from '@vue/test-utils'
import AgentDirectoryView from '@/components/agents/AgentDirectoryView.vue'

describe('AgentDirectoryView 桌面更多菜单', () => {
  it('提供桌面端更多入口并展开完整工具菜单', async () => {
    const wrapper = shallowMount(AgentDirectoryView, { props: { agents: [], onlineCount: 0 } })
    expect(wrapper.find('[data-testid="agent-directory-more-menu"]').exists()).toBe(false)
    await wrapper.get('[data-testid="agent-directory-more"]').trigger('click')
    const menu = wrapper.get('[data-testid="agent-directory-more-menu"]')
    for (const label of ['额度总览', '邀请码中心', '全军团档案', '记忆联搜', '全军团作品墙', '军团邮箱', '角色模板库', '系统设置']) {
      expect(menu.text()).toContain(label)
    }
  })
})
