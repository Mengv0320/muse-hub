<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { Plus, Trash2, X } from 'lucide-vue-next'
import { PLAYBOOK_ICON_KEYS, WORKFLOW_ROLES, playbookIcon, roleMeta } from '@/constants/workflowIcons'
import type { PlaybookCreateInput } from '@/types/tasks'
import { useOverlayLayer } from '@/components/layout/overlayLayer'

interface DraftStep { title: string; instruction: string; role: string; human: boolean }

const props = defineProps<{ open: boolean; submitting: boolean; roleOptions?: { value: string; label: string }[] }>()
const emit = defineEmits<{ (e: 'close'): void; (e: 'submit', payload: PlaybookCreateInput): void }>()

const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => props.open, root: () => dialogRoot.value, dismiss: () => emit('close') })

const MAX_STEPS = 10
const name = ref('')
const description = ref('')
const icon = ref('code')
const steps = ref<DraftStep[]>([])
const error = ref('')
const nameEl = ref<HTMLInputElement | null>(null)
const stepTitleEls = ref<HTMLInputElement[]>([])
const stepInstructionEls = ref<HTMLTextAreaElement[]>([])
const roleChoices = computed(() => {
  const base = WORKFLOW_ROLES.map((role) => ({ value: role, label: roleMeta(role).label }))
  const seen = new Set(base.map((role) => role.value))
  return [...base, ...(props.roleOptions ?? []).filter((role) => role.value && !seen.has(role.value))]
})

function blankStep(role = 'developer'): DraftStep {
  return { title: '', instruction: '', role, human: false }
}

watch(() => props.open, (open) => {
  if (!open) return
  name.value = ''
  description.value = ''
  icon.value = 'code'
  steps.value = [blankStep('developer'), blankStep('auditor')]
  error.value = ''
})

async function focusMissing(): Promise<boolean> {
  if (!name.value.trim()) {
    error.value = '请填写剧本名称'
    await nextTick()
    nameEl.value?.focus()
    return true
  }
  const blank = steps.value.findIndex((s) => !s.title.trim() || !s.instruction.trim())
  if (blank >= 0) {
    error.value = `第 ${blank + 1} 步缺少${steps.value[blank].title.trim() ? '执行说明' : '步骤标题'}`
    await nextTick()
    if (!steps.value[blank].title.trim()) stepTitleEls.value[blank]?.focus()
    else stepInstructionEls.value[blank]?.focus()
    return true
  }
  return false
}

async function submit() {
  if (props.submitting || (await focusMissing())) return
  emit('submit', {
    name: name.value.trim(),
    description: description.value.trim(),
    icon: icon.value,
    steps: steps.value.map((s) => ({
      title: s.title.trim(),
      instruction: s.instruction.includes('{topic}') ? s.instruction.trim() : `${s.instruction.trim()}：{topic}`,
      required_tags: s.role ? [s.role] : [],
      review_mode: s.human ? 'human' : 'auto',
    })),
  })
}
</script>

<template>
  <div v-if="open" ref="dialogRoot" class="fixed inset-0 z-50 bg-black/40 flex items-end sm:items-center justify-center p-0 sm:p-4 animate-fade" @click.self="emit('close')">
    <div class="w-full sm:w-[560px] max-h-[92dvh] bg-white rounded-t-2xl sm:rounded-2xl border border-[#EAEAEF] shadow-2xl flex flex-col overflow-hidden animate-popover" role="dialog" aria-modal="true" aria-label="新建协作剧本">
      <header class="h-12 px-4 flex items-center justify-between border-b border-[#EAEAEF] shrink-0">
        <p class="text-[13px] font-semibold text-[#111113]">新建协作剧本</p>
        <button type="button" aria-label="关闭" class="w-10 h-10 rounded-lg hover:bg-[#F4F4F5] text-[#52525B] flex items-center justify-center" @click="emit('close')" title="关闭"><X class="w-4 h-4" /></button>
      </header>
      <div class="flex-1 overflow-y-auto feishu-scroll p-4 space-y-3 text-xs">
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
          <input ref="nameEl" v-model="name" maxlength="64" aria-label="剧本名称" placeholder="剧本名称（必填）" :aria-invalid="error === '请填写剧本名称'" class="h-11 sm:h-10 px-3 rounded-xl border border-[#E4E4E8] text-[16px] sm:text-xs text-[#111113] outline-none focus:border-[#C7C7D1]" />
          <input v-model="description" maxlength="255" aria-label="一句话说明" placeholder="一句话说明" class="h-11 sm:h-10 px-3 rounded-xl border border-[#E4E4E8] text-[16px] sm:text-xs text-[#111113] outline-none focus:border-[#C7C7D1]" />
        </div>
        <div class="flex flex-wrap items-center gap-1.5">
          <span class="text-[11px] text-[#8A8A93] mr-1">图标</span>
          <button v-for="key in PLAYBOOK_ICON_KEYS" :key="key" type="button" :aria-label="'图标 ' + key" class="w-10 h-10 sm:w-8 sm:h-8 rounded-lg border flex items-center justify-center pressable" :class="icon === key ? 'border-[#18181B] bg-[#F4F4F5] text-[#111113]' : 'border-[#E4E4E8] text-[#52525B] hover:border-[#C7C7D1]'" @click="icon = key" :title="'图标 ' + key">
            <component :is="playbookIcon(key)" class="w-4 h-4" />
          </button>
        </div>
        <div v-for="(step, index) in steps" :key="index" class="p-3 rounded-xl border border-[#EAEAEF] bg-[#F7F7F8] space-y-2">
          <div class="flex items-center gap-2">
            <span class="w-5 h-5 rounded-md bg-white border border-[#E4E4E8] text-[#52525B] text-[10px] font-semibold flex items-center justify-center tabular-nums shrink-0">{{ index + 1 }}</span>
            <input ref="stepTitleEls" v-model="step.title" maxlength="120" aria-label="步骤标题" placeholder="步骤标题，如：实现与单测" class="flex-1 min-w-0 h-11 sm:h-10 px-2.5 rounded-xl border border-[#E4E4E8] bg-white text-[16px] sm:text-xs text-[#111113] outline-none focus:border-[#C7C7D1]" />
            <button v-if="steps.length > 1" type="button" title="删除步骤" aria-label="删除步骤" class="w-10 h-10 sm:w-8 sm:h-8 rounded-lg text-[#8A8A93] hover:text-red-600 hover:bg-[#FFF1F0] flex items-center justify-center shrink-0" @click="steps.splice(index, 1)"><Trash2 class="w-3.5 h-3.5" /></button>
          </div>
          <textarea ref="stepInstructionEls" v-model="step.instruction" rows="2" maxlength="4000" aria-label="执行说明" placeholder="执行说明，可用 {topic} 代表启动时填写的主题；未写时自动追加到末尾" class="w-full px-2.5 py-2 rounded-xl border border-[#E4E4E8] bg-white text-[16px] sm:text-xs text-[#111113] outline-none focus:border-[#C7C7D1] resize-none" />
          <div class="flex flex-wrap items-center gap-2">
            <select v-model="step.role" aria-label="步骤负责角色" class="h-11 sm:h-10 px-2 rounded-xl border border-[#E4E4E8] bg-white text-[16px] sm:text-xs text-[#111113] outline-none focus:border-[#C7C7D1]">
              <option value="">任意成员可领取</option>
              <option v-for="role in roleChoices" :key="role.value" :value="role.value">{{ role.label }}（{{ role.value }}）</option>
            </select>
            <label class="inline-flex items-center gap-1.5 text-[11px] text-[#52525B] cursor-pointer select-none">
              <input v-model="step.human" type="checkbox" class="accent-[#18181B]" />完成后需人工验收
            </label>
          </div>
        </div>
        <button v-if="steps.length < MAX_STEPS" type="button" class="w-full h-11 sm:h-10 rounded-xl border border-dashed border-[#C7C7D1] text-[#52525B] hover:border-[#111113] hover:text-[#111113] inline-flex items-center justify-center gap-1" @click="steps.push(blankStep())">
          <Plus class="w-3.5 h-3.5" />添加步骤（{{ steps.length }}/{{ MAX_STEPS }}）
        </button>
        <p v-if="error" class="text-[11px] text-red-600 dark:text-red-400" role="alert">{{ error }}</p>
      </div>
      <footer class="px-4 py-3 border-t border-[#EAEAEF] flex items-center gap-2 shrink-0 safe-bottom">
        <button type="button" class="flex-1 h-11 sm:h-10 rounded-xl border border-[#E4E4E8] text-xs text-[#52525B] hover:bg-[#F4F4F5]" @click="emit('close')">取消</button>
        <button type="button" :disabled="submitting" class="flex-1 h-11 sm:h-10 rounded-xl bg-[#18181B] hover:bg-[#27272A] text-white text-xs font-medium disabled:opacity-50" @click="submit">{{ submitting ? '保存中...' : '保存剧本' }}</button>
      </footer>
    </div>
  </div>
</template>
