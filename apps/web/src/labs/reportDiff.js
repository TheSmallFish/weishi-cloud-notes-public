function reportFields(snapshot) {
  if (snapshot.mode === 'pdf') return new Map()
  return new Map(snapshot.definition.sections.map(({ key, label }) => [
    key, { label, value: snapshot.sections[key] ?? '' },
  ]))
}

function recordContent(record) {
  return record ? [record.rows, record.steps, record.notes] : null
}

function attachmentChanges(before, after) {
  const beforeIds = new Set(before.map(file => file.id))
  const afterIds = new Set(after.map(file => file.id))
  const removed = before.filter(file => !afterIds.has(file.id))
  const added = after.filter(file => !beforeIds.has(file.id))
  const changes = []
  for (const file of removed) {
    const replacement = added.findIndex(item => item.name === file.name)
    if (replacement >= 0) added.splice(replacement, 1)
    changes.push({
      category: '附件', action: replacement >= 0 ? '替换' : '移除', name: file.name,
    })
  }
  return changes.concat(added.map(file => ({ category: '附件', action: '新增', name: file.name })))
}

export function reportChanges(before, after) {
  const changes = []
  const oldFields = reportFields(before)
  const newFields = reportFields(after)
  for (const key of new Set([...oldFields.keys(), ...newFields.keys()])) {
    const previous = oldFields.get(key)
    const current = newFields.get(key)
    if (!previous) changes.push({ category: '正文', action: '新增', name: current.label })
    else if (!current) changes.push({ category: '正文', action: '移除', name: previous.label })
    else if (previous.value !== current.value || previous.label !== current.label) {
      changes.push({ category: '正文', action: '修改', name: current.label })
    }
  }
  if (before.pdf?.id !== after.pdf?.id) {
    changes.push({
      category: '正文 PDF', action: before.pdf ? (after.pdf ? '替换' : '移除') : '新增',
      name: after.pdf?.name ?? before.pdf?.name,
    })
  }
  if (JSON.stringify(recordContent(before.record)) !== JSON.stringify(recordContent(after.record))) {
    changes.push({
      category: '材料', action: before.record ? (after.record ? '修改' : '移除') : '新增',
      name: '实验原始记录',
    })
  }
  return changes.concat(attachmentChanges(before.materials ?? [], after.materials ?? []))
}
