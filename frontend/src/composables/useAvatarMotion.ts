import { ref } from 'vue'

const KEY = 'muse-avatar-motion'

function read(): boolean {
  try {
    return localStorage.getItem(KEY) !== '0'
  } catch {
    return true
  }
}

/** Global switch: list and chat avatars play their Muse animation videos when on. */
export const avatarMotionEnabled = ref(read())

export function setAvatarMotion(enabled: boolean): void {
  avatarMotionEnabled.value = enabled
  try {
    localStorage.setItem(KEY, enabled ? '1' : '0')
  } catch {
    /* ignore storage failures */
  }
}

export function useAvatarMotion() {
  return { avatarMotionEnabled, setAvatarMotion }
}
