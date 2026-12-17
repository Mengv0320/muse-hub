<script setup lang="ts">
import { ref } from 'vue'
import { PlugZap } from 'lucide-vue-next'
import { agentApi } from '@/api/agents'
import { ApiError } from '@/api/client'
import { t as i18nText } from '@/i18n'

interface LlmPreset { key: string; label: string; baseUrl: string; modelId: string }

const PRESETS: LlmPreset[] = [
  { key: 'deepseek', label: 'DeepSeek', baseUrl: 'https://api.deepseek.com/v1', modelId: 'deepseek-chat' },
  { key: 'openai', label: 'OpenAI', baseUrl: 'https://api.openai.com/v1', modelId: 'gpt-4o-mini' },
  { key: 'openrouter', label: 'OpenRouter', baseUrl: 'https://openrouter.ai/api/v1', modelId: 'anthropic/claude-3.5-sonnet' },
  { key: 'gemini', label: 'Gemini (OpenAI)', baseUrl: 'https://generativelanguage.googleapis.com/v1beta/openai', modelId: 'gemini-2.5-flash' },
  { key: 'ollama', label: 'Ollama (Local)', baseUrl: 'http://host.docker.internal:11434/v1', modelId: 'qwen2.5' },
]

const props = defineProps<{
  baseUrl: string
  apiKey: string
  modelId: string
  hasSavedKey?: boolean
  agentId?: number | null
}>()

const emit = defineEmits<{
  (e: 'update:baseUrl', value: string): void
  (e: 'update:apiKey', value: string): void
  (e: 'update:modelId', value: string): void
}>()

const testing = ref(false)
const feedback = ref('')
const failed = ref(false)

function applyPreset(preset: LlmPreset): void {
  emit('update:baseUrl', preset.baseUrl)
  emit('update:modelId', preset.modelId)
  feedback.value = ''
}

async function testConnection(): Promise<void> {
  feedback.value = ''
  const url = props.baseUrl.trim()
  const model = props.modelId.trim()
  if (!url) { failed.value = true; feedback.value = i18nText('agents.0924'); return }
  if (!model) { failed.value = true; feedback.value = i18nText('agents.0925'); return }
  testing.value = true
  try {
    const res = await agentApi.testLlm({
      llm_base_url: url,
      llm_api_key: props.apiKey.trim() || undefined,
      model_id: model,
      agent_id: props.agentId ?? undefined,
    })
    failed.value = !res.ok
    feedback.value = res.ok
      ? i18nText('agents.0922', { ms: res.latency_ms })
      : res.error || i18nText('agents.0923')
  } catch (error) {
    failed.value = true
    feedback.value = error instanceof ApiError ? error.message : i18nText('agents.0923')
  } finally {
    testing.value = false
  }
}
</script>

<template>
  <div class="space-y-2.5 rounded-lg border border-[#E4E4E8] bg-[#F7F7F8] p-3">
    <div class="flex flex-wrap items-center gap-1.5">
      <span class="text-[11px] font-medium text-[#52525B]">{{ $t('agents.0906') }}</span>
      <button v-for="preset in PRESETS" :key="preset.key" type="button"
        class="min-h-10 px-2 py-0.5 rounded-full border border-[#EAEAEF] bg-white text-[11px] text-[#2563EB] hover:bg-[#EAEAEF] sm:min-h-0"
        @click="applyPreset(preset)">{{ preset.label }}</button>
    </div>
    <div class="space-y-1">
      <label class="text-[#52525B] font-medium">{{ $t('agents.0912') }}</label>
      <input :value="baseUrl" type="url" inputmode="url" :placeholder="$t('agents.0913')"
        class="min-h-10 w-full px-3 py-2 rounded-md border border-[#EAEAEF] bg-white focus:outline-none focus:border-[#2563EB]"
        @input="emit('update:baseUrl', ($event.target as HTMLInputElement).value)" />
      <p class="text-[11px] text-[#8A8A93]">{{ $t('agents.0914') }}</p>
    </div>
    <div class="space-y-1">
      <label class="text-[#52525B] font-medium">{{ $t('agents.0915') }}</label>
      <input :value="apiKey" type="password" autocomplete="off"
        :placeholder="hasSavedKey ? $t('agents.0916') : $t('agents.0917')"
        class="min-h-10 w-full px-3 py-2 rounded-md border border-[#EAEAEF] bg-white focus:outline-none focus:border-[#2563EB]"
        @input="emit('update:apiKey', ($event.target as HTMLInputElement).value)" />
    </div>
    <div class="space-y-1">
      <label class="text-[#52525B] font-medium">{{ $t('agents.0918') }}</label>
      <input :value="modelId" :placeholder="$t('agents.0919')"
        class="min-h-10 w-full px-3 py-2 rounded-md border border-[#EAEAEF] bg-white focus:outline-none focus:border-[#2563EB]"
        @input="emit('update:modelId', ($event.target as HTMLInputElement).value)" />
    </div>
    <div class="flex items-center gap-2">
      <button type="button" :disabled="testing"
        class="inline-flex min-h-10 items-center gap-1.5 rounded-md border border-[#EAEAEF] bg-white px-3 py-1.5 font-medium text-[#2563EB] hover:bg-[#F4F4F5] disabled:opacity-60 sm:min-h-0"
        @click="testConnection">
        <PlugZap class="h-3.5 w-3.5" />{{ testing ? $t('agents.0921') : $t('agents.0920') }}
      </button>
      <p v-if="feedback" class="text-[11px]" :class="failed ? 'text-[#B91C1C]' : 'text-[#15803D]'">{{ feedback }}</p>
    </div>
  </div>
</template>
