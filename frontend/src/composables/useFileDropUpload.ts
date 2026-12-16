import { ref } from 'vue'

export function useFileDropUpload(onFiles: (files: FileList) => void) {
  const dragDepth = ref(0)
  const isDragOver = ref(false)
  const hasFiles = (event: DragEvent) => Array.from(event.dataTransfer?.types ?? []).includes('Files')
  function onDragEnter(event: DragEvent) {
    if (!hasFiles(event)) return
    event.preventDefault()
    event.stopPropagation()
    dragDepth.value += 1
    isDragOver.value = true
  }
  function onDragOver(event: DragEvent) {
    if (!hasFiles(event)) return
    event.preventDefault()
    event.stopPropagation()
    if (event.dataTransfer) event.dataTransfer.dropEffect = 'copy'
  }
  function onDragLeave(event: DragEvent) {
    if (!hasFiles(event)) return
    event.stopPropagation()
    dragDepth.value = Math.max(0, dragDepth.value - 1)
    if (dragDepth.value === 0) isDragOver.value = false
  }
  function onDrop(event: DragEvent) {
    event.preventDefault()
    event.stopPropagation()
    dragDepth.value = 0
    isDragOver.value = false
    if (event.dataTransfer?.files.length) onFiles(event.dataTransfer.files)
  }
  return { isDragOver, onDragEnter, onDragOver, onDragLeave, onDrop }
}
