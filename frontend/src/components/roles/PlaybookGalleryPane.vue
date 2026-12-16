<script setup lang="ts">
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
    notify(errorText(error, '加载协作剧本失败'), 'error')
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
    notify(`已启动「${book.name}」，任务链已进入频道`, 'success')
    emit('openChannel', payload.channelId)
    launching.value = null
  } catch (error) {
    notify(errorText(error, '启动剧本失败'), 'error')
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
    notify(`已创建剧本「${created.name}」`, 'success')
  } catch (error) {
    notify(errorText(error, '创建剧本失败'), 'error')
  } finally {
    submitting.value = false
  }
}

async function removeBook(book: PlaybookOut) {
  if (!await confirmDialog(`确认删除剧本「${book.name}」？`)) return
  try {
    await playbookApi.remove(book.id)
    books.value = books.value.filter((item) => item.id !== book.id)
    notify('已删除剧本', 'success')
  } catch (error) {
    notify(errorText(error, '删除剧本失败'), 'error')
  }
}
</script>

<template>
  <div class="flex-1 overflow-y-auto feishu-scroll px-3.5 sm:px-6 py-4">
    <div class="max-w-[1200px] mx-auto space-y-4">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <p class="text-[11px] text-[#8A8A93] min-w-0">按顺序创建带前置依赖的任务链，前一步完成自动唤醒下一步；步骤按角色标识匹配成员（需先给成员应用对应角色卡）。<span v-if="books.length" class="text-[#52525B]" data-testid="playbook-ready-count"> · 角色就绪 {{ readyCount }}/{{ books.length }}</span></p>
        <button type="button" class="h-10 px-3 rounded-xl bg-[#18181B] pressable hover:bg-[#27272A] text-white text-xs font-medium inline-flex items-center justify-center gap-1 shrink-0 whitespace-nowrap" @click="creatorOpen = true">
          <Plus class="w-3.5 h-3.5" />新建剧本
        </button>
      </div>

      <div v-if="loading" class="py-10 text-center text-xs text-[#8A8A93]">正在加载协作剧本...</div>
      <div v-else-if="!books.length" class="py-10 text-center text-xs text-[#8A8A93]">还没有可用剧本，点击右上角新建。</div>
      <div v-else class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        <PlaybookCard v-for="book in books" :key="book.id" :book="book" :agents="props.agents ?? []" @launch="launching = book" @remove="removeBook(book)" />
      </div>
    </div>

    <PlaybookLaunchModal :book="launching" :channels="props.channels ?? []" :agents="props.agents ?? []" :submitting="submitting" @close="launching = null" @confirm="confirmLaunch" @open-roles="emit('openRoles', $event)" />
    <PlaybookCreatorModal :open="creatorOpen" :role-options="props.roleOptions ?? []" :submitting="submitting" @close="creatorOpen = false" @submit="createBook" />
  </div>
</template>
