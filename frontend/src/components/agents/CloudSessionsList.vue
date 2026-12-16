<!-- 挂载点：CloudSessionsModal.vue 会话列表区｜props: sessions/busyId；emits: action(session,action) / poke(session) / rename(session) / remove(session) -->
<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { ref } from 'vue'
import {
  Archive,
  ArchiveRestore,
  BellRing,
  Check,
  CornerDownRight,
  Loader2,
  MessageSquare,
  Pencil,
  Pin,
  PinOff,
  Trash2,
  X,
} from 'lucide-vue-next'
import { channelLabel, formatSessionTime, type CloudSession, type SessionAction } from '@/api/realtimeSessions'

const props = defineProps<{ sessions: CloudSession[]; busyId: string }>()
const emit = defineEmits<{
  (e: 'action', payload: { session: CloudSession; action: SessionAction }): void
  (e: 'poke', session: CloudSession): void
  (e: 'rename', session: CloudSession): void
  (e: 'remove', session: CloudSession): void
}>()

const pendingDelete = ref('')
const busy = (session: CloudSession) => props.busyId === session.id

function actions(session: CloudSession): Array<{ key: SessionAction; label: string; icon: unknown }> {
  return [
    { key: session.pinned ? 'unpin' : 'pin', label: session.pinned ? i18nText("agents.0267") : i18nText("agents.0264"), icon: session.pinned ? PinOff : Pin },
    {
      key: session.archived ? 'unarchive' : 'archive',
      label: session.archived ? i18nText("agents.0176") : i18nText("agents.0302"),
      icon: session.archived ? ArchiveRestore : Archive,
    },
  ]
}

function confirmDelete(session: CloudSession) {
  pendingDelete.value = ''
  emit('remove', session)
}
</script>

<template>
  <div class="flex flex-col">
    <div v-if="!sessions.length" class="flex flex-col items-center justify-center gap-2 px-4 py-12 text-center">
      <MessageSquare class="h-7 w-7 text-[#C9CDD4] dark:text-[#787882]" />
      <p class="text-[13px] text-[#8A8A93] dark:text-[#A9AEB8]">{{ $t('agents.0303') }}</p>
    </div>

    <article
      v-for="session in sessions"
      :key="session.id"
      class="flex flex-col gap-2 border-b border-[#F1F1F3] px-3 py-3 last:border-b-0 dark:border-[#2A2A31] sm:flex-row sm:items-start sm:gap-3"
    >
      <div class="flex min-w-0 flex-1 items-start gap-2.5">
        <div class="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F4F4F5] text-[#52525B] dark:bg-[#1E1F24] dark:text-[#C9CDD4]">
          <CornerDownRight v-if="session.is_thread" class="h-4 w-4" />
          <MessageSquare v-else class="h-4 w-4" />
        </div>
        <div class="min-w-0 flex-1">
          <div class="flex min-w-0 flex-wrap items-center gap-1.5">
            <p class="truncate text-[13px] font-medium text-[#111113] dark:text-[#E5E6EB]">{{ session.title }}</p>
            <span class="shrink-0 rounded border border-[#EAEAEF] px-1.5 py-0.5 text-[10px] font-medium text-[#52525B] dark:border-[#34343C] dark:text-[#C9CDD4]">{{ session.is_thread ? $t('agents.0304') : $t('agents.0305') }}</span>
            <span v-if="session.pinned" class="inline-flex shrink-0 items-center gap-1 rounded bg-[#F4F4F5] px-1.5 py-0.5 text-[10px] text-[#2563EB] dark:bg-[#1E2430] dark:text-[#60A5FA]">
              <Pin class="h-2.5 w-2.5" />{{ $t('agents.0234') }}</span>
            <span v-if="session.archived" class="inline-flex shrink-0 items-center gap-1 rounded bg-[#F4F4F5] px-1.5 py-0.5 text-[10px] text-[#8A8A93] dark:bg-[#1E1F24] dark:text-[#A9AEB8]">
              <Archive class="h-2.5 w-2.5" />{{ $t('agents.0306') }}</span>
            <span class="shrink-0 rounded bg-[#F4F4F5] px-1.5 py-0.5 text-[10px] text-[#52525B] dark:bg-[#1E1F24] dark:text-[#C9CDD4]">
              {{ channelLabel(session) }}
            </span>
          </div>
          <p class="mt-1 truncate text-[11px] text-[#8A8A93] dark:text-[#A9AEB8]">{{ $t('agents.0307') }}{{ formatSessionTime(session.updated_at) }}{{ $t('agents.0308') }}{{ formatSessionTime(session.created_at) }}
          </p>
        </div>
      </div>

      <div class="flex shrink-0 flex-wrap items-center gap-1 sm:justify-end">
        <template v-if="pendingDelete === session.id">
          <button
            type="button"
            class="inline-flex h-10 items-center gap-1 rounded-lg bg-[#EF4444] px-3 text-[12px] font-medium text-white hover:bg-[#DC2626] pressable"
            @click="confirmDelete(session)"
          >
            <Check class="h-3.5 w-3.5" />{{ $t('agents.0269') }}</button>
          <button
            type="button"
            :title="$t('common.0176')"
            class="flex h-10 w-10 items-center justify-center rounded-lg bg-[#F4F4F5] text-[#52525B] hover:bg-[#E5E6EB] dark:bg-[#1E1F24] dark:text-[#C9CDD4] pressable"
            @click="pendingDelete = ''"
           :aria-label="$t('common.0176')">
            <X class="h-4 w-4" />
          </button>
        </template>
        <template v-else>
          <button
            v-for="item in actions(session)"
            :key="item.key"
            type="button"
            :title="item.label"
            :disabled="busy(session)"
            class="flex h-10 w-10 items-center justify-center rounded-lg text-[#52525B] hover:bg-[#F4F4F5] disabled:opacity-40 dark:text-[#C9CDD4] dark:hover:bg-[#1E1F24] pressable"
            @click="emit('action', { session, action: item.key })"
           :aria-label="item.label">
            <component :is="item.icon" class="h-4 w-4" />
          </button>
          <button
            type="button"
            :title="$t('agents.0273')"
            :disabled="busy(session)"
            class="flex h-10 w-10 items-center justify-center rounded-lg text-[#52525B] hover:bg-[#F4F4F5] disabled:opacity-40 dark:text-[#C9CDD4] dark:hover:bg-[#1E1F24] pressable"
            @click="emit('rename', session)"
           :aria-label="$t('agents.0273')">
            <Pencil class="h-4 w-4" />
          </button>
          <button
            type="button"
            :title="$t('common.0184')"
            :disabled="busy(session)"
            class="flex h-10 w-10 items-center justify-center rounded-lg text-[#52525B] hover:bg-[#F4F4F5] disabled:opacity-40 dark:text-[#C9CDD4] dark:hover:bg-[#1E1F24] pressable"
            @click="emit('poke', session)"
           :aria-label="$t('common.0184')">
            <BellRing class="h-4 w-4" />
          </button>
          <button
            type="button"
            :title="$t('common.0193')"
            :disabled="busy(session)"
            class="flex h-10 w-10 items-center justify-center rounded-lg text-[#EF4444] hover:bg-[#FEF2F2] disabled:opacity-40 dark:hover:bg-[#2A1A1A] pressable"
            @click="pendingDelete = session.id"
           :aria-label="$t('common.0193')">
            <Loader2 v-if="busy(session)" class="h-4 w-4 animate-spin" />
            <Trash2 v-else class="h-4 w-4" />
          </button>
        </template>
      </div>
    </article>
  </div>
</template>
