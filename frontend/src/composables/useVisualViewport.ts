import { onBeforeUnmount, onMounted, ref } from 'vue'

const KEYBOARD_THRESHOLD = 120

/**
 * 软键盘 / 视觉视口检测。
 * 不直接改任何容器高度：只告诉组件“键盘是否弹起、可见区多高”，
 * 由外层组件决定隐藏底栏或贴合可见视口，避免与输入区双层补偿。
 */
export function useVisualViewport() {
  const keyboardOpen = ref(false)
  const viewportHeight = ref(0)
  const viewportTop = ref(0)

  function sync() {
    const vv = window.visualViewport
    if (!vv) {
      keyboardOpen.value = false
      viewportHeight.value = window.innerHeight
      viewportTop.value = 0
      return
    }
    viewportHeight.value = Math.round(vv.height)
    viewportTop.value = Math.round(vv.offsetTop)
    keyboardOpen.value = window.innerHeight - vv.height > KEYBOARD_THRESHOLD
  }

  onMounted(() => {
    sync()
    window.visualViewport?.addEventListener('resize', sync)
    window.visualViewport?.addEventListener('scroll', sync)
    window.addEventListener('resize', sync)
    window.addEventListener('orientationchange', sync)
  })

  onBeforeUnmount(() => {
    window.visualViewport?.removeEventListener('resize', sync)
    window.visualViewport?.removeEventListener('scroll', sync)
    window.removeEventListener('resize', sync)
    window.removeEventListener('orientationchange', sync)
  })

  return { keyboardOpen, viewportHeight, viewportTop }
}
