<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, onMounted, ref } from 'vue'
import { Brain, Loader2, Pencil, Plus, Trash2, X } from 'lucide-vue-next'
import { personalMemoryApi, type PersonalMemoryCategory, type PersonalMemoryRow } from '@/api/personalMemory'
import { ApiError } from '@/api/client'
import { confirmDialog } from '@/composables/useConfirm'

const emit = defineEmits<{ (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void }>()
const items = ref<PersonalMemoryRow[]>([])
const loading = ref(false)
const saving = ref(false)
const editing = ref<number | null>(null)
const content = ref('')
const category = ref<PersonalMemoryCategory>('fact')
const categories = computed<Array<{ value: PersonalMemoryCategory; label: string }>>(() => [
  { value: 'profile', label: i18nText("common.10435") }, { value: 'preference', label: i18nText("common.10436") },
  { value: 'rule', label: i18nText("common.10437") }, { value: 'fact', label: i18nText("chat.0016") },
])

async function load() {
  loading.value = true
  try { items.value = (await personalMemoryApi.list()).items } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : i18nText("common.10438"), tone: 'error' })
  } finally { loading.value = false }
}
function edit(row: PersonalMemoryRow) {
  editing.value = row.id; content.value = row.content; category.value = row.category
}
function reset() { editing.value = null; content.value = ''; category.value = 'fact' }
async function save() {
  if (!content.value.trim()) return
  saving.value = true
  try {
    const payload = { category: category.value, content: content.value.trim() }
    const saved = editing.value ? await personalMemoryApi.update(editing.value, payload)
      : await personalMemoryApi.create(payload)
    emit('toast', { text: i18nText("common.10439", { 0: saved.id }), tone: 'success' })
    reset(); await load()
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : i18nText("common.10440"), tone: 'error' })
  } finally { saving.value = false }
}
async function remove(row: PersonalMemoryRow) {
  if (!await confirmDialog(i18nText("common.10441", { 0: row.content.slice(0, 40) }))) return
  try { await personalMemoryApi.remove(row.id); emit('toast', { text: i18nText("settings.0001"), tone: 'success' }); await load() } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : i18nText("agents.0004"), tone: 'error' })
  }
}
onMounted(load)
</script>

<template>
  <section class="p-4 rounded-xl border border-[#EAEAEF] bg-[#FAFAFB] space-y-3">
    <div class="flex items-center gap-1.5 font-semibold text-[13px] text-[#111113]">
      <Brain class="w-4 h-4 text-[#52525B]" />{{ $t('settings.0002') }}</div>
    <p class="text-[11px] text-[#8A8A93]">{{ $t('settings.0003') }}</p>
    <div class="flex gap-2">
      <select v-model="category" :aria-label="$t('common.6143')" class="min-h-10 rounded-xl border border-[#EAEAEF] bg-white px-2 text-[11px]">
        <option v-for="c in categories" :key="c.value" :value="c.value">{{ c.label }}</option>
      </select>
      <textarea v-model="content" rows="2" maxlength="2000" :placeholder="$t('settings.0060')" class="min-h-10 min-w-0 flex-1 rounded-xl border border-[#EAEAEF] bg-white px-3 py-2 text-[16px] sm:text-[12px]" />
      <button :disabled="saving || !content.trim()" class="min-h-10 self-start rounded-xl bg-[#18181B] px-3 text-white text-xs font-medium disabled:opacity-50" @click="save">
        <Loader2 v-if="saving" class="inline w-3.5 h-3.5 animate-spin" /><Plus v-else class="inline w-3.5 h-3.5" />{{ editing ? $t('settings.0004') : $t('settings.0005') }}
      </button>
      <button v-if="editing" :title="$t('common.1009')" :aria-label="$t('common.1009')" class="min-h-10 self-start rounded-lg px-2 text-[#52525B]" @click="reset"><X class="w-4 h-4" /></button>
    </div>
    <p v-if="loading" class="text-[11px] text-[#8A8A93]"><Loader2 class="inline w-3.5 h-3.5 animate-spin" />{{ $t('agents.0332') }}</p>
    <p v-else-if="!items.length" class="text-[11px] text-[#8A8A93]">{{ $t('settings.0006') }}</p>
    <ul v-else class="space-y-2">
      <li v-for="row in items" :key="row.id" class="flex items-start gap-2 rounded-lg border border-[#EAEAEF] bg-white p-2.5">
        <span class="shrink-0 rounded bg-[#F4F4F5] px-1.5 py-0.5 text-[10px] text-[#52525B]">{{ categories.find(c => c.value === row.category)?.label || row.category }}</span>
        <p class="min-w-0 flex-1 whitespace-pre-wrap text-[11px] text-[#111113]">{{ row.content }}</p>
        <button :title="$t('vm.0066')" class="shrink-0 p-1 text-[#8A8A93] hover:text-[#111113]" @click="edit(row)" :aria-label="$t('vm.0066')"><Pencil class="w-3.5 h-3.5" /></button>
        <button :title="$t('agents.0270')" class="shrink-0 p-1 text-[#8A8A93] hover:text-[#DC2626]" @click="remove(row)" :aria-label="$t('agents.0270')"><Trash2 class="w-3.5 h-3.5" /></button>
      </li>
    </ul>
  </section>
</template>
