import test from 'node:test'
import assert from 'node:assert/strict'
import { resolveEntry } from '../src/workspace/desktopEntry.js'

test('only current actions supply the course, task, meeting and destination tab', async () => {
  for (const [role, kind, tab, meeting] of [
    ['student', 'checkin', 'meetings', 87], ['student', 'quiz', 'quiz'],
    ['student', 'revision', 'report'], ['teacher', 'review', 'review'],
    ['teacher', 'overdue-return', 'review'], ['teacher', 'requests', 'requests'],
  ]) {
    const action = { kind, tab, course_id: 4, task_id: kind === 'requests' ? null : 7, meeting_id: meeting }
    const entry = [role, kind, 4, action.task_id ?? 0, meeting ?? 0].join('.')
    const load = async path => {
      assert.equal(path, '/dashboard/' + role + '?preview_size=1')
      return { actions: [action] }
    }
    assert.equal((await resolveEntry(entry, role, load)).item, action)
    assert.equal(await resolveEntry(entry, role, async () => ({ actions: [] })), null)
    assert.equal(await resolveEntry(entry.replace('.4.', '.40.'), role, load), null)
    if (meeting) assert.equal(await resolveEntry(entry.replace('.87', '.88'), role, load), null)
  }
})

test('foreign roles and malformed shortcuts cannot select a destination', async () => {
  for (const target of ['teacher.review.4.7.0', 'admin.people', 'student./api', 'student.quiz.1.1.-1', null]) {
    assert.equal(await resolveEntry(target, 'student'), null)
  }
  assert.equal(await resolveEntry('admin.notices', 'admin'), null)
  assert.equal((await resolveEntry('admin.imports', 'admin')).tab, 'admin-lab')
  assert.equal((await resolveEntry('teacher.notices', 'teacher')).tab, 'notices')
  assert.equal((await resolveEntry('dashboard', 'student')).tab, 'dashboard')
  await assert.rejects(resolveEntry('student.quiz.1.1.0', 'student', async () => { throw Error('offline') }), /offline/)
})
