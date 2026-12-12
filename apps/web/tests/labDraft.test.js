import test from 'node:test'
import assert from 'node:assert/strict'
import { effectScope, ref } from 'vue'
import { hasPendingJournal, useLabDraft } from '../src/labs/useLabDraft.js'

function editor(t, kind, respond) {
  const scope = effectScope()
  const storage = new Map()
  const previous = Object.getOwnPropertyDescriptor(globalThis, 'localStorage')
  Object.defineProperty(globalThis, 'localStorage', {
    configurable: true,
    value: {
      getItem: key => storage.get(key) ?? null,
      setItem: (key, value) => storage.set(key, value),
      removeItem: key => storage.delete(key),
    },
  })
  t.after(() => {
    scope.stop()
    if (previous) Object.defineProperty(globalThis, 'localStorage', previous)
    else delete globalThis.localStorage
  })
  const requests = []
  t.mock.method(globalThis, 'fetch', async (path, request) => {
    assert.equal(path, '/api/labs/tasks/7/' + kind)
    assert.equal(request.method, 'PUT')
    const data = JSON.parse(request.body)
    requests.push(data)
    if (respond) return respond(data, requests.length)
    return Response.json({ ...data, revision: data.revision + 1 })
  })
  const task = { id: 7, journal: { revision: 1, rows: [], notes: '' }, report: { revision: 1, sections: {} } }
  const create = () => scope.run(() => useLabDraft({
    kind, task, login: 'student', writable: ref(true),
    emit(event, value) { if (event === 'saved') task[kind] = value },
  }))
  return { ...create(), create, task, requests, storage }
}

test('switching tabs immediately saves the reading and reopens the acknowledged revision', async t => {
  const view = editor(t, 'journal')
  view.draft.value.rows.push({ values: { voltage: 41.375 } })
  assert.equal(hasPendingJournal('student', 7), true)
  assert.equal(hasPendingJournal('student', 8), false)
  assert.equal(hasPendingJournal('other', 7), false)
  assert.equal(await view.flush(), true)
  assert.equal(hasPendingJournal('student', 7), false)
  const next = view.create()
  assert.equal(next.draft.value.rows[0].values.voltage, 41.375)
  assert.equal(next.draft.value.revision, 2)
  await next.flush()
  assert.equal(view.requests.length, 1)
})

test('a report saves after two idle seconds and its text survives remounting', async t => {
  t.mock.timers.enable({ apis: ['setTimeout'] })
  const view = editor(t, 'report')
  view.draft.value.sections.result = 'A'
  t.mock.timers.tick(1500)
  view.draft.value.sections.result = 'B'
  t.mock.timers.tick(1999)
  assert.equal(view.requests.length, 0)
  t.mock.timers.tick(1)
  assert.equal(view.requests.length, 1)
  await view.flush()
  assert.equal(view.state.value, '已保存')
  assert.equal(view.create().draft.value.sections.result, 'B')
  assert.equal(view.requests.length, 1)
})

test('preview and autosave share a write and wait for edits typed in flight', async t => {
  let release
  const waiting = new Promise(resolve => { release = resolve })
  const view = editor(t, 'report', async (data, n) => {
    if (n === 1) await waiting
    return Response.json({ ...data, revision: data.revision + 1 })
  })
  view.draft.value.sections.result = 'A'
  const save = view.flush()
  view.draft.value.sections.result = 'B'
  const preview = view.flush()
  assert.equal(view.requests.length, 1)
  release()
  assert.deepEqual(await Promise.all([save, preview]), [true, true])
  assert.deepEqual(view.requests.map(body => body.revision), [1, 2])
  assert.equal(view.task.report.sections.result, 'B')
  assert.equal(view.task.report.revision, 3)
})

test('connection failure keeps the reading recoverable and prevents navigation until retry', async t => {
  const view = editor(t, 'journal', (data, n) => {
    if (n === 1) throw new Error('offline')
    return Response.json({ ...data, revision: data.revision + 1 })
  })
  view.draft.value.notes = '复测'
  assert.equal(await view.flush(), false)
  assert.equal(view.task.journal.notes, '')
  const restored = view.create()
  assert.equal(restored.draft.value.notes, '复测')
  assert.equal(await restored.flush(), true)
  assert.equal(view.task.journal.notes, '复测')
  assert.equal(view.storage.size, 0)
})

test('a version conflict requires a choice and loading the server draft clears the local copy', async t => {
  const server = { revision: 2, sections: { result: '另一台设备' } }
  const view = editor(t, 'report', () => Response.json(
    { detail: { code: 'REPORT_CONFLICT', server } }, { status: 409 },
  ))
  view.draft.value.sections.result = '本机'
  assert.equal(await view.flush(), false)
  assert.equal(await view.flush(), false)
  assert.equal(view.requests.length, 1)
  assert.equal(view.conflict.value.revision, 2)
  assert.equal(view.draft.value.sections.result, '本机')
  view.resolve(false)
  assert.deepEqual(view.create().draft.value, server)
  assert.equal(view.storage.size, 0)
})
