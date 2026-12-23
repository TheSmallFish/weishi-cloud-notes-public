// A desktop shortcut is only a hint. Re-resolve it against the signed-in role's live queue.
export async function resolveEntry(entry, role, load) {
  if (entry === 'dashboard') return { tab: 'dashboard' }
  if (typeof entry !== 'string' || !entry.startsWith(role + '.')) return null
  if (role === 'admin') {
    if (entry === 'admin.imports') return { tab: 'admin-lab' }
    if (entry === 'admin.people') return { tab: 'people' }
    return null
  }
  if (role !== 'student' && role !== 'teacher') return null
  if (entry === role + '.notices') return { tab: 'notices' }
  if (!/^[a-z]+\.[a-z-]+\.\d+\.\d+\.\d+$/.test(entry)) return null
  const { actions } = await load('/dashboard/' + role + '?preview_size=1')
  const item = actions.find(action =>
    [role, action.kind, action.course_id, action.task_id ?? 0, action.meeting_id ?? 0].join('.') === entry)
  return item ? { item } : null
}
