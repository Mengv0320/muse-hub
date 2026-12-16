<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { ref, watch } from 'vue'
import { X, Lock, Eye, EyeOff, ShieldAlert } from 'lucide-vue-next'
import { channelApi } from '@/api/channels'
import { ApiError } from '@/api/client'
import type { AgentOut, ChannelOut, MessageOut } from '@/types/muse'
import { useOverlayLayer } from '@/components/layout/overlayLayer'

const props = defineProps<{ open: boolean; channel: ChannelOut | null; agents: AgentOut[] }>()
const emit = defineEmits<{ (e: 'close'): void; (e: 'sent', msg: MessageOut): void }>()

const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => props.open, root: () => dialogRoot.value, dismiss: () => emit('close') })

const targetAgentId = ref<number | ''>('')
const label = ref(i18nText("chat.0094"))
const account = ref('')
const secret = ref('')
const note = ref('')
const showSecret = ref(false)
const submitting = ref(false)
const errorMsg = ref('')
const submitted = ref(false)

const LABEL_PRESETS = [i18nText("chat.0094"), i18nText("chat.0095"), i18nText("chat.0096"), 'API Key / Token']

watch(
  () => props.open,
  (isOpen) => {
    if (!isOpen) {
      account.value = ''
      secret.value = ''
      note.value = ''
      showSecret.value = false
      errorMsg.value = ''
      submitted.value = false
      return
    }
    if (props.channel?.channel_type === 'dm' && props.channel.dm_agent_id) {
      targetAgentId.value = props.channel.dm_agent_id
    } else if (props.agents.length) {
      targetAgentId.value = props.agents[0].id
    }
  },
)

async function submit() {
  submitted.value = true
  errorMsg.value = ''
  if (!props.channel) return
  if (!targetAgentId.value) {
    errorMsg.value = i18nText("chat.0097")
    return
  }
  if (!secret.value.trim()) {
    errorMsg.value = i18nText("chat.0098")
    return
  }
  submitting.value = true
  try {
    const msg = await channelApi.secretDispatch(props.channel.id, {
      target_agent_id: Number(targetAgentId.value),
      label: label.value.trim() || i18nText("chat.0099"),
      account: account.value.trim() || undefined,
      secret: secret.value,
      note: note.value.trim() || undefined,
    })
    emit('sent', msg)
    emit('close')
  } catch (err) {
    errorMsg.value = err instanceof ApiError ? err.message : i18nText("chat.0100")
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div v-if="open" ref="dialogRoot" class="fixed inset-0 bg-black/45 backdrop-blur-[2px] flex items-center justify-center p-4 z-50 animate-fade">
    <div role="dialog" aria-modal="true" :aria-label="$t('common.1324')" class="w-full max-w-md rounded-2xl bg-white shadow-[0_20px_50px_rgba(0,0,0,0.12)] border border-[#EAEAEF] overflow-hidden animate-popover">
      <div class="px-5 py-3.5 border-b border-[#EAEAEF] flex items-center justify-between">
        <div class="flex items-center gap-2">
          <Lock class="w-4 h-4 text-[#111113]" />
          <div>
            <h2 class="text-[14px] font-semibold text-[#111113]">{{ $t('chat.0101') }}</h2>
            <p class="text-[11px] text-[#8A8A93]">{{ $t('chat.0102') }}</p>
          </div>
        </div>
        <button type="button" :title="$t('vm.0037')" :aria-label="$t('common.1373')" class="w-10 h-10 rounded-lg pressable text-[#52525B] hover:text-[#111113] hover:bg-[#F4F4F5] flex items-center justify-center" @click="emit('close')"><X class="w-4 h-4" /></button>
      </div>

      <form class="p-5 space-y-3 text-xs" @submit.prevent="submit">
        <div class="flex items-start gap-2 rounded-xl border border-[#EAEAEF] bg-[#FAFAFB] px-3 py-2.5 text-[11px] leading-relaxed text-[#52525B]">
          <ShieldAlert class="w-3.5 h-3.5 text-[#111113] shrink-0 mt-0.5" />
          <span><b class="text-[#111113]">{{ $t('chat.0103') }}</b>{{ $t('chat.0104') }}</span>
        </div>
        <div class="space-y-1">
          <label class="text-[#52525B] font-medium" for="secret-target">{{ $t('chat.0105') }}</label>
          <select id="secret-target" v-model="targetAgentId" required class="w-full px-3 py-2 rounded-xl border bg-white text-[16px] sm:text-[14px] focus:outline-none focus:border-[#18181B]" :class="submitted && !targetAgentId ? 'border-[#DC2626]' : 'border-[#EAEAEF]'">
            <option v-if="!agents.length" value="">{{ $t('chat.0106') }}</option>
            <option v-for="a in agents" :key="a.id" :value="a.id">@{{ a.handle }} · {{ a.display_name }}</option>
          </select>
          <p v-if="submitted && !targetAgentId" class="text-[11px] text-[#DC2626]">{{ $t('chat.0107') }}</p>
        </div>

        <div class="space-y-1.5">
          <label class="text-[#52525B] font-medium">{{ $t('chat.0108') }}</label>
          <div class="flex flex-wrap gap-1.5">
            <button v-for="p in LABEL_PRESETS" :key="p" type="button" class="min-h-10 px-2.5 py-1 rounded-full text-[11px] border transition" :class="label === p ? 'bg-[#18181B] border-[#18181B] text-white' : 'bg-[#FAFAFB] border-[#EAEAEF] text-[#52525B] hover:border-[#18181B]'" @click="label = p">
              {{ p }}
            </button>
          </div>
        </div>

        <div class="space-y-1">
          <label class="text-[#52525B] font-medium">{{ $t('chat.0109') }}</label>
          <input v-model="account" type="text" :placeholder="$t('chat.0245')" class="w-full px-3 py-2 rounded-xl border border-[#EAEAEF] bg-white text-[16px] sm:text-[14px] focus:outline-none focus:border-[#18181B]" />
        </div>

        <div class="space-y-1">
          <label class="text-[#52525B] font-medium">{{ $t('chat.0110') }}</label>
          <div class="relative">
            <input v-model="secret" :type="showSecret ? 'text' : 'password'" required :placeholder="$t('chat.0246')" class="w-full pl-3 pr-10 py-2 rounded-xl border border-[#EAEAEF] bg-white text-[16px] sm:text-[14px] focus:outline-none focus:border-[#18181B]" />
            <button type="button" :aria-label="showSecret ? $t('chat.0111') : $t('chat.0112')" class="absolute right-1 top-1/2 -translate-y-1/2 w-10 h-10 flex items-center justify-center text-[#8A8A93] hover:text-[#111113]" @click="showSecret = !showSecret" :title="showSecret ? $t('chat.0111') : $t('chat.0112')">
              <EyeOff v-if="showSecret" class="w-4 h-4" /><Eye v-else class="w-4 h-4" />
            </button>
          </div>
        </div>

        <div class="space-y-1">
          <label class="text-[#52525B] font-medium">{{ $t('chat.0113') }}</label>
          <input v-model="note" type="text" :placeholder="$t('chat.0247')" class="w-full px-3 py-2 rounded-xl border border-[#EAEAEF] bg-white text-[16px] sm:text-[14px] focus:outline-none focus:border-[#18181B]" />
        </div>

        <p v-if="errorMsg" class="text-[#DC2626] bg-[#FEF2F2] border border-[#FECACA] px-3 py-2 rounded-lg flex items-center gap-1.5">
          <ShieldAlert class="w-3.5 h-3.5 shrink-0" />{{ errorMsg }}
        </p>

        <div class="flex justify-end gap-2 pt-2">
          <button type="button" class="min-h-10 px-3.5 rounded-xl bg-[#F4F4F5] hover:bg-[#EAEAEF] text-[#111113]" @click="emit('close')">{{ $t('agents.0048') }}</button>
          <button type="submit" :disabled="submitting" class="min-h-10 px-4 rounded-xl bg-[#18181B] hover:bg-[#27272A] disabled:opacity-50 text-white font-medium inline-flex items-center gap-1.5">
            <Lock class="w-3.5 h-3.5" />{{ submitting ? $t('chat.0114') : $t('chat.0115') }}
          </button>
        </div>
      </form>
    </div>
  </div>
</template>
