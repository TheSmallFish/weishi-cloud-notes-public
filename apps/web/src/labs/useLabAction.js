import { ref } from 'vue'
import { useNotice } from '../workspace/useNotice.js'
import { explain } from './labApi.js'

export function useLabAction(expire) {
  const busy = ref(false)
  const error = ref('')
  const { notice: status, showNotice: showStatus, clearNotice: clearStatus } = useNotice()

  async function run(action, message = '') {
    if (busy.value) return
    busy.value = true
    error.value = ''
    clearStatus()
    try {
      const result = await action()
      if (message) showStatus(message)
      return result
    } catch (failure) {
      if (failure.code === 'SESSION_EXPIRED') expire()
      else error.value = explain(failure)
    } finally {
      busy.value = false
    }
  }
  return { busy, error, status, showStatus, clearStatus, run }
}
