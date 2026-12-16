<script setup lang="ts">
import { onMounted, ref } from 'vue'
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
const categories: Array<{ value: PersonalMemoryCategory; label: string }> = [
  { value: 'profile', label: '身份' }, { value: 'preference', label: '偏好' },
  { value: 'rule', label: '规则' }, { value: 'fact', label: '事实' },
]

async function load() {
  loading.value = true
  try { items.value = (await personalMemoryApi.list()).items } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : '加载个人记忆失败', tone: 'error' })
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
    emit('toast', { text: `已保存记忆 #${saved.id}（所有 Agent 共用）`, tone: 'success' })
    reset(); await load()
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : '保存个人记忆失败', tone: 'error' })
  } finally { saving.value = false }
}
async function remove(row: PersonalMemoryRow) {
  if (!await confirmDialog(`确认删除个人记忆：${row.content.slice(0, 40)}？`)) return
  try { await personalMemoryApi.remove(row.id); emit('toast', { text: '已删除该记忆', tone: 'success' }); await load() } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : '删除失败', tone: 'error' })
  }
}
onMounted(load)
</script>

<template>
  <section class="p-4 rounded-xl border border-[#EAEAEF] bg-[#FAFAFB] space-y-3">
    <div class="flex items-center gap-1.5 font-semibold text-[13px] text-[#111113]">
      <Brain class="w-4 h-4 text-[#52525B]" />个人记忆 · 所有 Agent 共用
    </div>
    <p class="text-[11px] text-[#8A8A93]">主人画像、偏好和规则统一注入每个 Agent 的上下文，可随时纠正或遗忘。</p>
    <div class="flex gap-2">
      <select v-model="category" aria-label="记忆分类" class="min-h-10 rounded-xl border border-[#EAEAEF] bg-white px-2 text-[11px]">
        <option v-for="c in categories" :key="c.value" :value="c.value">{{ c.label }}</option>
      </select>
      <textarea v-model="content" rows="2" maxlength="2000" placeholder="例如：我喜欢先看结论；所有回复使用北京时间..." class="min-h-10 min-w-0 flex-1 rounded-xl border border-[#EAEAEF] bg-white px-3 py-2 text-[16px] sm:text-[12px]" />
      <button :disabled="saving || !content.trim()" class="min-h-10 self-start rounded-xl bg-[#18181B] px-3 text-white text-xs font-medium disabled:opacity-50" @click="save">
        <Loader2 v-if="saving" class="inline w-3.5 h-3.5 animate-spin" /><Plus v-else class="inline w-3.5 h-3.5" />{{ editing ? '保存修改' : '添加记忆' }}
      </button>
      <button v-if="editing" title="取消编辑" aria-label="取消编辑" class="min-h-10 self-start rounded-lg px-2 text-[#52525B]" @click="reset"><X class="w-4 h-4" /></button>
    </div>
    <p v-if="loading" class="text-[11px] text-[#8A8A93]"><Loader2 class="inline w-3.5 h-3.5 animate-spin" /> 加载中…</p>
    <p v-else-if="!items.length" class="text-[11px] text-[#8A8A93]">还没有个人记忆。</p>
    <ul v-else class="space-y-2">
      <li v-for="row in items" :key="row.id" class="flex items-start gap-2 rounded-lg border border-[#EAEAEF] bg-white p-2.5">
        <span class="shrink-0 rounded bg-[#F4F4F5] px-1.5 py-0.5 text-[10px] text-[#52525B]">{{ categories.find(c => c.value === row.category)?.label || row.category }}</span>
        <p class="min-w-0 flex-1 whitespace-pre-wrap text-[11px] text-[#111113]">{{ row.content }}</p>
        <button title="编辑" class="shrink-0 p-1 text-[#8A8A93] hover:text-[#111113]" @click="edit(row)" aria-label="编辑"><Pencil class="w-3.5 h-3.5" /></button>
        <button title="删除" class="shrink-0 p-1 text-[#8A8A93] hover:text-[#DC2626]" @click="remove(row)" aria-label="删除"><Trash2 class="w-3.5 h-3.5" /></button>
      </li>
    </ul>
  </section>
</template>
