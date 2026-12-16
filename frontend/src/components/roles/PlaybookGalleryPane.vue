<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, onMounted, ref } from 'vue'
import { confirmDialog } from '@/composables/useConfirm'
import { Plus } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { playbookApi } from '@/api/playbooks'
import type { ChannelOut } from '@/types/channels'
import type { PlaybookCreateInput, PlaybookOut } from '@/types/tasks'
import type { AgentOut } from '@/types/agents'
import PlaybookCard from './PlaybookCard.vue'
import PlaybookCreatorModal from './PlaybookCreatorModal.vue'
import PlaybookLaunchModal from './PlaybookLaunchModal.vue'
import { playbookCoverage } from './rolePlaybookCoverage'

const props = defineProps<{
  channels?: ChannelOut[]
  agents?: AgentOut[]
  roleOptions?: { value: string; label: string }[]
}>()
const emit = defineEmits<{
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
  (e: 'openChannel', channelId: number): void
  (e: 'openRoles', tag: string): void
}>()

const books = ref<PlaybookOut[]>([])
const loading = ref(false)
const submitting = ref(false)
const launching = ref<PlaybookOut | null>(null)
const creatorOpen = ref(false)
const readyCount = computed(() => books.value.filter((book) => playbookCoverage(book, props.agents ?? []).ready).length)

function notify(text: string, tone: 'info' | 'success' | 'error') {
  emit('toast', { text, tone })
}

function errorText(error: unknown, fallback: string): string {
  return error instanceof ApiError ? error.message : fallback
}

onMounted(async () => {
  loading.value = true
  try {
    books.value = await playbookApi.list()
  } catch (error) {
    notify(errorText(error, i18nText("roles.0147")), 'error')
  } finally {
    loading.value = false
  }
})

async function confirmLaunch(payload: { channelId: number; topic: string }) {
  const book = launching.value
  if (!book || submitting.value || !payload.channelId || !payload.topic.trim()) return
  submitting.value = true
  try {
    await playbookApi.launch(book.id, { channel_id: payload.channelId, topic: payload.topic.trim() })
    notify(i18nText("roles.0148", { 0: book.name }), 'success')
    emit('openChannel', payload.channelId)
    launching.value = null
  } catch (error) {
    notify(errorText(error, i18nText("roles.0149")), 'error')
  } finally {
    submitting.value = false
  }
}

async function createBook(payload: PlaybookCreateInput) {
  if (submitting.value) return
  submitting.value = true
  try {
    const created = await playbookApi.create(payload)
    books.value = [...books.value, created]
    creatorOpen.value = false
    notify(i18nText("roles.0150", { 0: created.name }), 'success')
  } catch (error) {
    notify(errorText(error, i18nText("roles.0151")), 'error')
  } finally {
    submitting.value = false
  }
}

async function removeBook(book: PlaybookOut) {
  if (!await confirmDialog(i18nText("roles.0152", { 0: book.name }))) return
  try {
    await playbookApi.remove(book.id)
    books.value = books.value.filter((item) => item.id !== book.id)
    notify(i18nText("roles.0153"), 'success')
  } catch (error) {
    notify(errorText(error, i18nText("roles.0154")), 'error')
  }
}
</script>

<template>
  <div class="flex-1 overflow-y-auto feishu-scroll px-3.5 sm:px-6 py-4">
    <div class="max-w-[1200px] mx-auto space-y-4">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <p class="text-[11px] text-[#8A8A93] min-w-0">{{ $t('roles.0155') }}<span v-if="books.length" class="text-[#52525B]" data-testid="playbook-ready-count">{{ $t('roles.0156') }}{{ readyCount }}/{{ books.length }}</span></p>
        <button type="button" class="h-10 px-3 rounded-xl bg-[#18181B] pressable hover:bg-[#27272A] text-white text-xs font-medium inline-flex items-center justify-center gap-1 shrink-0 whitespace-nowrap" @click="creatorOpen = true">
          <Plus class="w-3.5 h-3.5" />{{ $t('roles.0157') }}</button>
      </div>

      <div v-if="loading" class="py-10 text-center text-xs text-[#8A8A93]">{{ $t('roles.0158') }}</div>
      <div v-else-if="!books.length" class="py-10 text-center text-xs text-[#8A8A93]">{{ $t('roles.0159') }}</div>
      <div v-else class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        <PlaybookCard v-for="book in books" :key="book.id" :book="book" :agents="props.agents ?? []" @launch="launching = book" @remove="removeBook(book)" />
      </div>
    </div>

    <PlaybookLaunchModal :book="launching" :channels="props.channels ?? []" :agents="props.agents ?? []" :submitting="submitting" @close="launching = null" @confirm="confirmLaunch" @open-roles="emit('openRoles', $event)" />
    <PlaybookCreatorModal :open="creatorOpen" :role-options="props.roleOptions ?? []" :submitting="submitting" @close="creatorOpen = false" @submit="createBook" />
  </div>
</template>
