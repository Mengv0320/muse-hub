<script setup lang="ts">
import { computed } from 'vue'
import { Play, Trash2, UserCheck } from 'lucide-vue-next'
import { playbookIcon, roleMeta } from '@/constants/workflowIcons'
import type { PlaybookOut } from '@/types/tasks'
import type { AgentOut } from '@/types/agents'
import { playbookCoverage } from './rolePlaybookCoverage'

const props = withDefaults(defineProps<{ book: PlaybookOut; agents?: AgentOut[] }>(), { agents: () => [] })
const emit = defineEmits<{ (e: 'launch'): void; (e: 'remove'): void }>()

const icon = computed(() => playbookIcon(props.book.icon))
const humanSteps = computed(() => props.book.steps.filter((s) => s.review_mode === 'human').length)
const coverage = computed(() => playbookCoverage(props.book, props.agents))
const missingLabels = computed(() => coverage.value.missing.map((tag) => roleMeta(tag).label).join(' / '))
</script>

<template>
  <article class="rounded-2xl bg-white border border-[#EAEAEF] hover:border-[#C7C7D1] transition-colors flex flex-col overflow-hidden">
    <header class="px-4 pt-4 flex items-start gap-3">
      <span class="w-10 h-10 rounded-xl bg-[#F4F4F5] text-[#52525B] flex items-center justify-center shrink-0"><component :is="icon" class="w-5 h-5" /></span>
      <div class="min-w-0 flex-1">
        <h3 class="text-[15px] font-semibold text-[#111113] truncate">{{ book.name }}</h3>
        <div class="mt-0.5 flex items-center gap-1.5 text-[11px] text-[#8A8A93]">
          <span>{{ book.builtin ? $t('roles.0128') : $t('roles.0129') }}</span>
          <span>· {{ book.steps.length }}{{ $t('tasks.0066') }}</span>
          <span v-if="humanSteps">· {{ humanSteps }}{{ $t('roles.0130') }}</span>
          <span v-if="coverage.ready" class="text-emerald-700" data-testid="playbook-ready">{{ $t('roles.0131') }}</span>
          <span v-else class="text-amber-700" data-testid="playbook-missing">{{ $t('roles.0132') }}{{ missingLabels || $t('roles.0133') }}</span>
        </div>
      </div>
      <button v-if="!book.builtin" type="button" :title="$t('common.4334')" :aria-label="$t('common.4334')" class="w-10 h-10 sm:w-8 sm:h-8 -mr-1.5 rounded-lg pressable text-[#8A8A93] hover:text-red-600 hover:bg-[#FFF1F0] flex items-center justify-center shrink-0" @click="emit('remove')">
        <Trash2 class="w-3.5 h-3.5" />
      </button>
    </header>

    <div class="px-4 pt-2.5 pb-4 space-y-3 text-xs flex-1">
      <p class="text-[#52525B] leading-relaxed">{{ book.description || $t('roles.0134') }}</p>
      <ol class="space-y-2">
        <li v-for="(step, index) in book.steps" :key="index" class="relative flex gap-2.5">
          <span v-if="index < book.steps.length - 1" class="absolute left-[11px] top-6 bottom-[-10px] w-px bg-[#EAEAEF]" />
          <span class="relative z-[1] w-[23px] h-[23px] rounded-lg bg-[#F4F4F5] text-[#52525B] flex items-center justify-center shrink-0" :title="roleMeta(step.required_tags[0]).label">
            <component :is="roleMeta(step.required_tags[0]).icon" class="w-3.5 h-3.5" />
          </span>
          <div class="min-w-0 flex-1 pt-0.5">
            <div class="flex items-center gap-1.5 min-w-0">
              <span class="text-[12px] font-medium text-[#111113] truncate">{{ step.title }}</span>
              <span v-if="step.review_mode === 'human'" class="inline-flex items-center gap-0.5 px-1.5 py-px rounded-md bg-amber-50 text-amber-700 dark:bg-amber-500/10 dark:text-amber-300 text-[10px] shrink-0"><UserCheck class="w-3 h-3" />{{ $t('roles.0135') }}</span>
            </div>
            <p class="text-[10px] text-[#8A8A93] truncate">{{ step.required_tags.length ? step.required_tags.map((t) => roleMeta(t).label).join(' / ') : $t('roles.0136') }}</p>
          </div>
        </li>
      </ol>
    </div>

    <footer class="px-4 py-3 border-t border-[#EAEAEF] bg-white">
      <button type="button" class="w-full h-11 sm:h-10 rounded-xl bg-[#18181B] pressable hover:bg-[#27272A] text-white text-xs font-medium inline-flex items-center justify-center gap-1.5" @click="emit('launch')">
        <Play class="w-3.5 h-3.5" />{{ $t('roles.0137') }}</button>
    </footer>
  </article>
</template>
