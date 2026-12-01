import { onScopeDispose, ref } from 'vue'

const NOTICE_DURATION_MS = 4500

export function useNotice() {
  const notice = ref('')
  let timer
  let active = true

  function clearNotice() {
    clearTimeout(timer)
    notice.value = ''
  }

  function showNotice(message) {
    if (!active) return
    clearTimeout(timer)
    notice.value = message
    timer = setTimeout(clearNotice, NOTICE_DURATION_MS)
  }

  onScopeDispose(() => {
    active = false
    clearTimeout(timer)
  })
  return { notice, showNotice, clearNotice }
}
