import { computed, ref, watch, type Ref } from 'vue'

/** Client-side pagination for lists the backend already returns in one payload. */
export function useClientPager<T>(source: Ref<T[]>, pageSize = 20) {
  const page = ref(1)
  const total = computed(() => source.value.length)
  const pages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))
  const items = computed(() => {
    const start = (page.value - 1) * pageSize
    return source.value.slice(start, start + pageSize)
  })
  const hasPrev = computed(() => page.value > 1)
  const hasNext = computed(() => page.value < pages.value)

  function next() {
    if (hasNext.value) page.value += 1
  }

  function prev() {
    if (hasPrev.value) page.value -= 1
  }

  function reset() {
    page.value = 1
  }

  watch(pages, (value) => {
    if (page.value > value) page.value = value
  })

  return { page, pages, total, items, hasPrev, hasNext, next, prev, reset }
}
