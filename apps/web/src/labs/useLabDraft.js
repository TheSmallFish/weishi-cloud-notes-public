import { onScopeDispose, ref, watch } from 'vue'
import { at, explain, lab } from './labApi.js'

const SAVE_DELAY_MS = 2_000
const copy = value => JSON.parse(JSON.stringify(value))
const storageKey = (kind, login, taskId) => `weishi/${kind}/${login}/${taskId}`

function readCache(key) {
  try { return localStorage.getItem(key) } catch { return null }
}

export function hasPendingJournal(login, taskId) {
  return !!readCache(storageKey('journal', login, taskId))
}

// Each editor owns a working copy. The task only receives acknowledged revisions.
export function useLabDraft({ kind, task, login, writable, emit, prepare = value => value, validate, onEdit }) {
  const key = storageKey(kind, login, task.id)
  const path = `/tasks/${task.id}/${kind}`
  const initial = task[kind]
  const draft = ref(copy(initial))
  const conflict = ref(null)
  const saving = ref(false)
  const error = ref('')
  const state = ref(initial.revision ? savedLabel(initial) : '尚未保存')
  let cached = readCache(key)
  let timer
  let pending
  let edits = 0
  let dirty = false
  let applying = false
  let disposed = false

  function savedLabel(data) {
    return data.saved_at ? '已保存 ' + at(data.saved_at) : '已保存'
  }

  function persist() {
    cached = JSON.stringify(draft.value)
    try { localStorage.setItem(key, cached) }
    catch { state.value = '本机缓存不可用，请保存后再离开' }
  }

  function apply(data) {
    applying = true
    draft.value = copy(data)
    applying = false
    dirty = false
    conflict.value = null
    error.value = ''
    state.value = savedLabel(data)
    // A second tab may already have written a newer draft under the same key.
    if (cached && readCache(key) === cached) {
      try { localStorage.removeItem(key) } catch { /* Storage is unavailable. */ }
    }
    cached = null
    emit('saved', data)
  }

  function reportFailure(failure) {
    if (failure.code === (kind === 'journal' ? 'JOURNAL_CONFLICT' : 'REPORT_CONFLICT')) {
      conflict.value = failure.detail.server
    }
    if (failure.code === 'SESSION_EXPIRED') emit('expired')
    state.value = conflict.value ? '需核对版本' : '待同步'
    error.value = explain(failure)
  }

  // Only one write can be in flight. Typing during that write must not be
  // overwritten by its response or leave a tab waiting on an older revision.
  async function writeChanges() {
    saving.value = true
    error.value = ''
    try {
      while (dirty && !disposed) {
        const problem = validate?.(draft.value)
        if (problem) {
          error.value = problem
          state.value = '待修改'
          return false
        }
        const sent = edits
        state.value = '正在保存…'
        const saved = await lab(path, 'PUT', prepare(copy(draft.value)))
        if (sent === edits) apply(saved)
        else {
          applying = true
          draft.value.revision = saved.revision
          applying = false
          persist()
        }
      }
      return !dirty
    } catch (failure) {
      reportFailure(failure)
      return false
    } finally {
      saving.value = false
    }
  }

  async function flush(force = false) {
    clearTimeout(timer)
    if (conflict.value) return false
    if (pending) return pending
    if (!dirty && !force) return true
    if (!writable.value) return false
    dirty = true
    pending = writeChanges().finally(() => { pending = null })
    return pending
  }

  function schedule() {
    clearTimeout(timer)
    if (!conflict.value && !saving.value) timer = setTimeout(() => flush(), SAVE_DELAY_MS)
  }

  watch(draft, () => {
    if (applying || !writable.value) return
    edits += 1
    dirty = true
    state.value = '待保存'
    error.value = ''
    onEdit?.()
    persist()
    schedule()
  }, { deep: true, flush: 'sync' })

  function resolve(keepLocal) {
    const server = conflict.value
    if (!keepLocal) return apply(server)
    conflict.value = null
    draft.value.revision = server.revision
    return flush(true)
  }

  async function clearDraft() {
    if (saving.value || conflict.value) return false
    clearTimeout(timer)
    try {
      const cleared = await lab(path + '?revision=' + draft.value.revision, 'DELETE')
      apply(cleared)
      onEdit?.()
      return true
    } catch (failure) {
      reportFailure(failure)
      return false
    }
  }

  if (cached && writable.value) {
    try {
      const local = JSON.parse(cached)
      if (Number.isInteger(local?.revision) && (kind === 'journal' ? Array.isArray(local.rows) : local.sections)) {
        draft.value = { ...copy(initial), ...local }
        state.value = '已恢复本机草稿'
        if (local.revision !== initial.revision) {
          clearTimeout(timer)
          conflict.value = initial
          state.value = '需核对版本'
        }
      }
    } catch { /* Ignore an unreadable cache and display the server copy. */ }
  }
  onScopeDispose(() => {
    disposed = true
    clearTimeout(timer)
  })

  return { draft, state, conflict, saving, error, flush, resolve, clearDraft }
}
