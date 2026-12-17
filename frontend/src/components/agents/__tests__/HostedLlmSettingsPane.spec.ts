import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import HostedLlmSettingsPane from '@/components/agents/HostedLlmSettingsPane.vue'
import { agentApi } from '@/api/agents'
import { setLocale } from '@/i18n'

const baseProps = { baseUrl: '', apiKey: '', modelId: '' }

describe('HostedLlmSettingsPane', () => {
  afterEach(() => setLocale('zh-CN'))

  it('fills the DeepSeek preset base URL and model ID', async () => {
    const wrapper = mount(HostedLlmSettingsPane, { props: baseProps })
    const button = wrapper.findAll('button').find((item) => item.text() === 'DeepSeek')
    await button!.trigger('click')
    expect(wrapper.emitted('update:baseUrl')?.[0]).toEqual(['https://api.deepseek.com/v1'])
    expect(wrapper.emitted('update:modelId')?.[0]).toEqual(['deepseek-chat'])
  })

  it('fills the Ollama local preset base URL and model ID', async () => {
    const wrapper = mount(HostedLlmSettingsPane, { props: baseProps })
    const button = wrapper.findAll('button').find((item) => item.text().includes('Ollama'))
    await button!.trigger('click')
    expect(wrapper.emitted('update:baseUrl')?.[0]).toEqual(['http://host.docker.internal:11434/v1'])
    expect(wrapper.emitted('update:modelId')?.[0]).toEqual(['qwen2.5'])
  })

  it('calls testLlm and shows the latency on success', async () => {
    const spy = vi.spyOn(agentApi, 'testLlm').mockResolvedValue({
      ok: true, latency_ms: 420, reply_preview: 'OK', error: null,
    })
    const wrapper = mount(HostedLlmSettingsPane, {
      props: { baseUrl: 'https://api.deepseek.com/v1', apiKey: 'sk-test', modelId: 'deepseek-chat' },
    })
    const button = wrapper.findAll('button').find((item) => item.text().includes('测试连接'))
    await button!.trigger('click')
    await flushPromises()
    expect(spy).toHaveBeenCalledWith({
      llm_base_url: 'https://api.deepseek.com/v1', llm_api_key: 'sk-test',
      model_id: 'deepseek-chat', agent_id: undefined,
    })
    expect(wrapper.text()).toContain('连接成功 · 420ms')
    spy.mockRestore()
  })

  it('renders authentic English without Chinese text', () => {
    setLocale('en-US')
    const wrapper = mount(HostedLlmSettingsPane, { props: baseProps })
    expect(wrapper.text()).not.toMatch(/[\u4e00-\u9fff]/)
    expect(wrapper.text()).toContain('Test Connection')
  })
})
