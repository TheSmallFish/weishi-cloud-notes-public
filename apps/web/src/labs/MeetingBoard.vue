<script setup>
import LabState from './LabState.vue'
import FilePicker, { fileTypes } from '../workspace/FilePicker.vue'
import FeedbackMessage from '../workspace/FeedbackMessage.vue'
import PagedList from '../workspace/PagedList.vue'
import { nextTick, onMounted, ref } from 'vue'
import { at, attendanceStates, dateField, iso, lab, requestLabels, stateLabels, upload } from './labApi.js'
import { useLabAction } from './useLabAction.js'

const props = defineProps({ task: Object, members: Array, meeting: Number })
const emit = defineEmits(['refresh', 'expired'])
const { run, busy, error, status, clearStatus } = useLabAction(() => emit('expired'))
const editing = ref(null)
const request = ref(null)
const checkins = ref({})
const corrections = ref(null)

onMounted(async () => {
  if (!props.meeting) return
  await nextTick()
  document.getElementById('meeting-' + props.meeting)?.scrollIntoView({ block: 'nearest' })
})

function edit(row) {
  editing.value = row ? {
    id: row.id, label: row.label, place: row.place, kind: row.kind, starts_at: dateField(row.starts_at),
    opens_at: dateField(row.opens_at), closes_at: dateField(row.closes_at),
    limited: row.students !== null, students: row.students ?? [], reason: '',
  } : { label: '', place: '', kind: 'regular', starts_at: '', opens_at: '', closes_at: '',
    limited: false, students: [], reason: '' }
}
function update(path, method, body, message, clear) {
  return run(async () => {
    await lab(path, method, body)
    clear?.()
    emit('refresh')
  }, message)
}
function save() {
  const { id, limited, students, ...form } = editing.value
  return update('/tasks/' + props.task.id + '/meetings' + (id ? '/' + id : ''), id ? 'PUT' : 'POST', {
    ...form, starts_at: iso(form.starts_at), opens_at: iso(form.opens_at), closes_at: iso(form.closes_at),
    students: limited ? students : null, reason: form.reason || null,
  }, '课次已保存。', () => { editing.value = null })
}
function apply() {
  return run(async () => {
    const form = request.value
    if (form.evidence && !form.evidence_id) {
      const item = await upload('/tasks/' + props.task.id + '/materials', form.evidence, { kind: 'request' })
      form.evidence_id = item.id
    }
    const { evidence, ...body } = form
    await lab('/courses/' + props.task.course_id + '/requests', 'POST', { ...body, task_id: props.task.id })
    request.value = null
    emit('refresh')
  }, '申请已登记，可在课程的申请页查看。')
}
function checkin(id) {
  return update('/tasks/' + props.task.id + '/meetings/' + id + '/checkin', 'POST', { code: checkins.value[id] }, '签到结果已保存。')
}
function correct() {
  const { meeting, student, ...body } = corrections.value
  return update('/tasks/' + props.task.id + '/meetings/' + meeting + '/attendance/' + student, 'PUT', body,
    '考勤已核实。', () => { corrections.value = null })
}
</script>

<template>
  <section class="lab-space">
    <div class="lab-head"><h2>课次与签到</h2>
      <button v-if="task.teacher && !task.archived && task.status === 'published'" class="primary lab-inline" @click="edit(null)">安排课次</button>
      <button v-if="!task.teacher && !task.archived && task.active && task.status === 'published'" class="secondary"
        @click="request = { kind: 'makeup', reason: '' }">申请补做</button>
    </div>
    <FeedbackMessage :message="error" kind="error" @dismiss="error = ''" /><FeedbackMessage :message="status" @dismiss="clearStatus" />
    <form v-if="editing" class="lab-form" @submit.prevent="save">
      <div class="form-line">
        <label>课次名称<input v-model="editing.label" required></label>
        <label>地点<input v-model="editing.place" required></label>
        <label>类型<select v-model="editing.kind"><option value="regular">正常课次</option><option value="makeup">补做课次</option></select></label>
      </div>
      <div class="form-line">
        <label>上课时间<input v-model="editing.starts_at" type="datetime-local" required></label>
        <label>签到开放<input v-model="editing.opens_at" type="datetime-local" required></label>
        <label>签到截止<input v-model="editing.closes_at" type="datetime-local" required></label>
      </div>
      <label class="lab-check"><input v-model="editing.limited" type="checkbox">分批安排成员</label>
      <div v-if="editing.limited" class="scroll-region lab-chips" tabindex="0" aria-label="补做课次参与人员">
        <label v-for="person in members" :key="person.id" class="lab-check">
          <input v-model="editing.students" :value="person.id" type="checkbox">{{ person.name }}
        </label>
      </div>
      <label v-if="editing.id">调整原因<input v-model="editing.reason" required></label>
      <div class="controls"><button class="primary lab-inline" :disabled="busy">保存课次</button>
        <button class="quiet" type="button" @click="editing = null">取消</button></div>
    </form>
    <form v-if="request" class="lab-form" @submit.prevent="apply">
      <h3>{{ requestLabels[request.kind] }}申请</h3>
      <label>申请原因<textarea v-model="request.reason" required></textarea></label>
      <FilePicker label="证明材料（选填）" :accept="fileTypes.documents"
        :file="request.evidence" :disabled="busy" @select="request.evidence = $event; request.evidence_id = null" />
      <div class="controls"><button class="primary lab-inline" :disabled="busy">提交申请</button>
        <button class="quiet" type="button" :disabled="busy" @click="request = null">取消</button></div>
    </form>
    <p v-if="!task.meetings.length" class="lab-note">暂无课次安排。</p>
    <PagedList :items="task.meetings" label="课次分页" :target-id="meeting" v-slot="{ rows }">
      <article v-for="row in rows" :id="'meeting-' + row.id" :key="row.id" class="lab-card" :class="{ 'lab-card--target': row.id === meeting }">
        <div class="lab-head"><h3>{{ row.label }}</h3>
          <span class="lab-state">{{ row.historical ? '原课次' : row.kind === 'makeup' ? '补做课次' : '正常课次' }}</span>
        </div>
        <p>{{ at(row.starts_at) }} · {{ row.place }}</p>
        <p class="lab-meta">签到 {{ at(row.opens_at) }} 至 {{ at(row.closes_at) }}</p>
        <template v-if="task.teacher">
          <p>签到码 <code>{{ row.code }}</code></p>
          <button v-if="!task.archived && task.status === 'published'" class="quiet" @click="edit(row)">调整课次与签到码</button>
          <details><summary>考勤名单</summary>
            <p v-if="!row.roster.length" class="lab-note">本课次暂无学生。</p>
            <div class="scroll-region scroll-list" tabindex="0" aria-label="课次考勤名册">
              <div v-for="person in row.roster" :key="person.id" class="lab-head">
                <span>{{ person.name }} · {{ stateLabels[person.status] }}<small v-if="person.historical">（原名单）</small></span>
                <button class="quiet" @click="corrections = { meeting: row.id, student: person.id, status: 'present', reason: '' }">核实</button>
              </div>
            </div>
            <form v-if="corrections?.meeting === row.id" class="lab-form" @submit.prevent="correct">
              <label>正式状态<select v-model="corrections.status"><option v-for="key in attendanceStates" :key="key" :value="key">{{ stateLabels[key] }}</option></select></label>
              <label>原因<input v-model="corrections.reason" required></label>
              <button class="primary lab-inline" :disabled="busy">保存考勤</button>
            </form>
          </details>
        </template>
        <template v-else>
          <p>本人考勤 <LabState :state="row.attendance" /></p>
          <template v-if="!row.historical && !task.archived && task.active && task.status === 'published'">
            <form v-if="row.attendance === 'pending'" class="form-line" @submit.prevent="checkin(row.id)">
              <label>课次签到码<input v-model="checkins[row.id]" required autocomplete="off"></label><button class="primary lab-inline" :disabled="busy">签到</button>
            </form>
            <div class="controls">
              <button class="quiet" @click="request = { kind: 'leave', meeting_id: row.id, reason: '' }">申请请假</button>
              <button class="quiet" @click="request = { kind: 'checkin', meeting_id: row.id, reason: '' }">申请补签</button>
            </div>
          </template>
        </template>
      </article>
    </PagedList>
  </section>
</template>
