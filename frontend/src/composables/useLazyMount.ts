import { t as i18nText } from '@/i18n'
// 首次打开才挂载异步弹窗：载荷与草稿在打开时传入，挂载后保活以免重复加载。
import { defineAsyncComponent, defineComponent, h, ref, watch, type AsyncComponentLoader, type Component, type Ref } from 'vue'

export function useLazyMount(source: () => unknown): Ref<boolean> {
  const mounted = ref(false)
  watch(
    source,
    (value) => {
      if (value) mounted.value = true
    },
    { immediate: true },
  )
  return mounted
}

const ChunkErrorFallback = defineComponent({
  name: 'ChunkErrorFallback',
  props: { open: { type: Boolean, default: true } },
  emits: ['close'],
  setup(props, { emit }) {
    return () => {
      if (!props.open) return null
      return h(
        'div',
        { class: 'fixed inset-0 z-[80] flex items-center justify-center bg-black/45 p-4' },
        h(
          'div',
          { class: 'w-full max-w-sm rounded-2xl border border-[#DEE0E3] bg-white p-5 shadow-2xl space-y-3 dark:border-[#3A3F47] dark:bg-[#25282D]' },
          [
            h('p', { class: 'text-sm font-semibold text-[#18181B] dark:text-[#E5E6EB]' }, i18nText("common.0033")),
            h('p', { class: 'text-xs leading-5 text-[#646A73] dark:text-[#A6A9AD]' }, i18nText("common.0034")),
            h('div', { class: 'flex justify-end gap-2 pt-1' }, [
              h('button', { type: 'button', class: 'h-9 rounded-lg border border-[#DEE0E3] px-3 text-xs text-[#646A73] dark:border-[#3A3F47] dark:text-[#C9CDD4]', onClick: () => emit('close') }, i18nText("vm.0037")),
              h('button', { type: 'button', class: 'h-9 rounded-lg bg-[#18181B] px-3 text-xs font-medium text-white', onClick: () => window.location.reload() }, i18nText("common.0035")),
            ]),
          ],
        ),
      )
    }
  },
})

/** Async modal loader with retries and a recoverable fallback so a transient 502 does not disable the modal forever. */
export function defineResilientModal<T extends Component = Component>(loader: AsyncComponentLoader<T>): T {
  return defineAsyncComponent({
    loader,
    errorComponent: ChunkErrorFallback,
    onError(_error, retry, fail, attempts) {
      if (attempts <= 2) window.setTimeout(retry, 400 * attempts)
      else fail()
    },
  })
}
