<script setup>
import LabEntry from './LabEntry.vue'
import CourseProgress from './CourseProgress.vue'
import LabState from './LabState.vue'
import FeedbackMessage from '../workspace/FeedbackMessage.vue'
import PagedList from '../workspace/PagedList.vue'
import ConfirmAction from '../workspace/ConfirmAction.vue'
import { computed, onMounted, ref } from 'vue'
import { BookOpen, ChartNoAxesColumn, ClipboardList, Clock3, MapPin, Megaphone, Settings, Users } from 'lucide-vue-next'
import SectionTabs from '../workspace/SectionTabs.vue'
import CoursePage from '../courses/CoursePage.vue'
import { COURSE_SEARCH_LIMIT } from '../api/courses.js'
import DefinitionForm from './DefinitionForm.vue'
import { at, attendanceStates, dateField, iso, joinLabels, lab, labPath, requestLabels, stateLabels } from './labApi.js'
import { useLabAction } from './useLabAction.js'

const props = defineProps({ id: Number, initialTab: String })
const emit = defineEmits(['task', 'expired', 'removed'])
const { busy, error, status, run, clearStatus } = useLabAction(() => emit('expired'))
const tab = ref(props.initialTab || 'tasks')
const course = ref(null)
const templates = ref([])
const editing = ref(false)
const memberQuery = ref('')
const memberScope = ref('active')
const roster = computed(() => {
  const query = memberQuery.value.trim().toLowerCase()
  return (course.value?.members ?? []).filter(person =>
    (memberScope.value === 'all' || person.active === (memberScope.value === 'active')) &&
    [person.name, person.personnel_id].some(value => value.toLowerCase().includes(query)))
})
const taskQuery = ref('')
const taskState = ref('')
const announcement = ref('')
const withdrawal = ref('')
const archiveReason = ref('')
const settings = ref({})
const memberEdit = ref({ personnel_id: '', active: true, reason: '' })
const generating = ref(false)
const batch = ref({ template_id: '', course_ids: [props.id], due_at: '' })
const decision = ref(null)
const makeup = ref([])
const blockerLabels = { members: '在课或历史成员', tasks: '实验任务或草稿', teaching_records: '公告或其他教学记录' }
const deletionExplanation = computed(() => course.value?.archived
  ? '已结课，课程与历史记录一并保留。'
  : '这门课已有' + (course.value?.delete_blockers ?? []).map(kind => blockerLabels[kind]).join('、') +
    '。教学结束后可选择结课，保留已有数据。')
const courseSections = [
  { id: 'tasks', label: '实验与待办', icon: BookOpen }, { id: 'announcements', label: '公告', icon: Megaphone },
  { id: 'requests', label: '申请', icon: ClipboardList },
]
const teacherSections = [...courseSections, { id: 'members', label: '课程成员', icon: Users },
  { id: 'progress', label: '课程汇总', icon: ChartNoAxesColumn },
  { id: 'settings', label: '课程设置', icon: Settings }]

function openSection(id) {
  if (id === 'settings') openSettings()
  else tab.value = id
}

const filteredTasks = computed(() => course.value?.tasks.filter((task) =>
  (!taskState.value || [task.status, task.report_state].includes(taskState.value)) &&
  task.title.toLowerCase().includes(taskQuery.value.trim().toLowerCase())) ?? [])
const batchQuery = ref('')
const unfinished = computed(() => (course.value?.tasks ?? []).reduce((sum, task) => ({
  drafts: sum.drafts + (task.status === 'draft' ? 1 : 0),
  owed: sum.owed + (task.owed ?? 0), pending: sum.pending + (task.pending ?? 0),
  returned: sum.returned + (task.returned ?? 0), overdue: sum.overdue + (task.return_overdue ?? 0),
}), { drafts: 0, owed: 0, pending: 0, returned: 0, overdue: 0 }))

async function reload() {
  course.value = await lab('/courses/' + props.id)
}

function openSettings() {
  const row = course.value
  settings.value = { name: row.name, description: row.description, join_mode: row.join_mode, renew_code: false }
  tab.value = 'settings'
}

function change(path, method, body, message, done = () => {}) {
  return run(async () => {
    const result = await lab('/courses/' + props.id + path, method, body)
    done(result)
    await reload()
  }, message)
}

function removeCourse() {
  return run(async () => {
    await lab('/courses/' + props.id, 'DELETE')
    emit('removed')
  })
}

function generate() {
  return run(async () => {
    await lab('/templates/generate', 'POST', {
      template_id: Number(batch.value.template_id), course_ids: batch.value.course_ids, due_at: iso(batch.value.due_at),
    })
    generating.value = false
    await reload()
  }, '已生成实验草稿。')
}

function editDecision(row) {
  decision.value = {
    id: row.id, approved: row.status !== 'rejected', decision: '', makeup_id: row.makeup_id ?? null,
    extension_at: '', attendance_status: null,
    legacy_makeup: row.legacy_makeup ? { meeting_id: null, restore_extension: false, extension_at: '' } : null,
  }
  makeup.value = []
  if (row.kind === 'makeup') {
    run(async () => {
      const task = await lab('/tasks/' + row.task_id)
      makeup.value = task.meetings.filter((item) => item.kind === 'makeup')
      if (decision.value?.id === row.id && row.extension_at === task.participant_settings[row.student_id]?.extension_at) {
        decision.value.extension_at = dateField(row.extension_at)
      }
    })
  }
}

function submitDecision() {
  const { id, legacy_makeup, ...body } = decision.value
  const previous = legacy_makeup && { ...legacy_makeup, extension_at: iso(legacy_makeup.extension_at) }
  return change('/requests/' + id, 'PUT', {
    ...body, extension_at: iso(body.extension_at), legacy_makeup: previous,
  },
    '申请已处理。', () => { decision.value = null })
}

onMounted(() => run(async () => {
  await reload()
  if (course.value.teacher) {
    templates.value = await lab('/templates')
  }
}))
</script>

<template>
  <section class="lab-space">
    <FeedbackMessage :message="error" kind="error" @dismiss="error = ''" />
    <FeedbackMessage :message="status" @dismiss="clearStatus" />
    <template v-if="course">
      <header class="lab-context">
        <span class="work-icon" data-tone="blue"><BookOpen :size="21" aria-hidden="true" /></span>
        <div><p class="lab-meta">{{ course.term }} <span v-if="course.archived" class="lab-state">已结课</span></p>
          <h1>{{ course.name }}</h1><p v-if="course.description" class="lab-wrap">{{ course.description }}</p></div>
      </header>
      <SectionTabs :items="course.teacher ? teacherSections : courseSections" :active="tab" label="课程功能" @select="openSection" />
      <template v-if="tab === 'tasks'">
        <div v-if="course.teacher && !course.archived" class="controls">
          <button class="primary lab-inline" @click="editing = !editing">新建实验草稿</button>
          <button v-if="templates.length" class="secondary" @click="generating = !generating">从模板批量生成</button>
        </div>
        <DefinitionForm v-if="editing" :members="course.members" :templates="templates" :busy="busy" @cancel="editing = false"
          @save="body => change('/tasks', 'POST', body, '实验草稿已保存。', () => { editing = false })" />
        <form v-if="generating" class="lab-form" @submit.prevent="generate">
          <label>实验模板<select v-model="batch.template_id" required><option value="">请选择</option>
            <option v-for="item in templates" :key="item.id" :value="item.id">{{ item.title }}</option></select></label>
          <label>截止时间<input v-model="batch.due_at" type="datetime-local" required></label>
          <fieldset>
            <legend>课程 · 已选 {{ batch.course_ids.length }} 门</legend>
            <label>查找课程<input type="search" v-model="batchQuery" :maxlength="COURSE_SEARCH_LIMIT" @keydown.enter.prevent></label>
            <CoursePage role="teacher" section="active" :query="batchQuery" label="生成草稿的课程分页"
              :disabled="busy" @expired="emit('expired')" v-slot="{ rows, loading }">
              <p v-if="!rows.length" class="lab-note">没有匹配的在授课程。</p>
              <label v-for="item in rows" :key="item.id" class="lab-check">
                <input v-model="batch.course_ids" type="checkbox" :disabled="busy || loading" :value="item.id">{{ item.name }} · {{ item.term }}
              </label>
            </CoursePage>
          </fieldset>
          <button class="primary lab-inline" :disabled="busy || !batch.course_ids.length">生成草稿</button>
        </form>
        <div class="form-line">
          <label>搜索实验<input v-model="taskQuery" type="search"></label>
          <label>状态<select v-model="taskState">
            <option value="">全部</option><option value="published">已发布</option>
            <option v-if="course.teacher" value="draft">草稿</option><option v-else value="returned">需修订</option>
            <option value="withdrawn">已撤销</option>
          </select></label>
        </div>
        <p v-if="!filteredTasks.length" class="lab-note">当前没有符合条件的实验。</p>
        <PagedList :items="filteredTasks" label="实验任务分页" :reset-key="taskQuery + ':' + taskState" v-slot="{ rows }">
          <LabEntry v-for="task in rows" :key="task.id" :title="task.title" action="打开实验"
            :state="course.teacher || task.status === 'withdrawn' ? task.status : task.report_state"
            @open="emit('task', task.id)">
            <p class="lab-meta">
              <Clock3 :size="15" aria-hidden="true" />
              <span>截止 {{ at(task.effective_due) }}<template v-if="course.teacher"> · {{ task.pending }} 份待批阅</template></span>
            </p>
            <p v-if="task.next_meeting" class="lab-meta">
              <MapPin :size="15" aria-hidden="true" />
              <span>近期课次 {{ at(task.next_meeting.starts_at) }} · {{ task.next_meeting.place }}</span>
            </p>
          </LabEntry>
        </PagedList>
      </template>
      <template v-else-if="tab === 'announcements'">
        <form v-if="course.teacher && !course.archived" class="lab-form" @submit.prevent="change('/announcement', 'POST', { text: announcement }, '公告已发布。', () => { announcement = '' })">
          <label>公告正文<textarea v-model="announcement" required></textarea></label>
          <button class="primary lab-inline" :disabled="busy">发布公告</button>
        </form>
        <p v-if="!course.announcements.length" class="lab-note">暂无公告。</p>
        <PagedList :items="course.announcements" label="课程公告分页" v-slot="{ rows }">
          <article v-for="note in rows" :key="note.id" class="lab-card">
            <p class="lab-wrap">{{ note.message }}</p><p class="lab-meta">{{ at(note.created_at) }}</p>
          </article>
        </PagedList>
      </template>
      <template v-else-if="tab === 'requests'">
        <form v-if="!course.teacher && course.active && !course.archived" class="lab-form"
          @submit.prevent="change('/requests', 'POST', { kind: 'withdrawal', reason: withdrawal }, '退课申请已提交。', () => { withdrawal = '' })">
          <label>退课原因<textarea v-model="withdrawal" required></textarea></label>
          <button class="primary lab-inline" :disabled="busy">申请退课</button>
        </form>
        <p v-if="!course.requests.length" class="lab-note">暂无申请。</p>
        <PagedList :items="course.requests" label="出勤申请分页" v-slot="{ rows }">
          <article v-for="row in rows" :key="row.id" class="lab-card">
            <div class="lab-head"><h3>{{ row.student }} · {{ requestLabels[row.kind] }}</h3><LabState :state="row.status" /></div>
            <p class="lab-wrap">{{ row.reason }}</p>
            <a v-if="row.evidence_id" :href="labPath + '/materials/' + row.evidence_id" download>下载证明材料</a>
            <p v-if="row.decision" class="lab-note">处理意见 {{ row.decision }}</p>
            <div v-if="course.teacher && !course.archived" class="controls">
              <button class="secondary" :disabled="busy" @click="editDecision(row)">{{ row.status === 'pending' ? '处理申请' : '更正处理结果' }}</button>
            </div>
            <form v-if="decision?.id === row.id" class="lab-form" @submit.prevent="submitDecision">
              <label>处理结果<select v-model="decision.approved"><option :value="true">批准</option><option :value="false">驳回</option></select></label>
              <label>处理意见<textarea v-model="decision.decision" required></textarea></label>
              <label v-if="row.status === 'approved' && ['leave', 'checkin'].includes(row.kind) && !decision.approved">
                更正后的正式考勤<select v-model="decision.attendance_status" required><option :value="null">请选择</option>
                  <option v-for="item in attendanceStates" :key="item" :value="item">{{ stateLabels[item] }}</option>
                </select>
              </label>
              <fieldset v-if="decision.legacy_makeup" class="lab-form">
                <legend>旧申请原安排</legend>
                <label>从原补做名单移除<select v-model="decision.legacy_makeup.meeting_id" :disabled="busy">
                  <option :value="null">保留现有名单</option>
                  <option v-for="item in makeup.filter(item => item.students?.includes(row.student_id))"
                    :key="item.id" :value="item.id">{{ item.label }}</option>
                </select></label>
                <label class="lab-check"><input v-model="decision.legacy_makeup.restore_extension" type="checkbox"> 恢复原个人截止时间</label>
                <label v-if="decision.legacy_makeup.restore_extension">
                  原个人截止时间（留空恢复任务截止时间）<input v-model="decision.legacy_makeup.extension_at" type="datetime-local">
                </label>
              </fieldset>
              <template v-if="row.kind === 'makeup' && decision.approved">
                <label>补做课次<select v-model="decision.makeup_id" required><option :value="null">请选择已安排的补做课次</option>
                  <option v-for="item in makeup" :key="item.id" :value="item.id">{{ item.label }}</option></select></label>
                <label>个人延期<input v-model="decision.extension_at" type="datetime-local"></label>
              </template>
              <button class="primary lab-inline" :disabled="busy">保存处理结果</button>
            </form>
          </article>
        </PagedList>
      </template>
      <CourseProgress v-else-if="tab === 'progress' && course.teacher" :course-id="course.id"
        @expired="emit('expired')" />
      <template v-else-if="tab === 'members'">
        <div class="form-line">
          <label>成员范围<select v-model="memberScope">
            <option value="active">在课学生</option><option value="historical">历史学生</option><option value="all">全部学生</option>
          </select></label>
          <label>姓名或学号<input v-model="memberQuery" type="search"></label>
        </div>
        <p v-if="!roster.length" class="lab-note">当前范围内没有符合条件的学生。</p>
        <PagedList :items="roster" label="课程名册分页" :reset-key="memberScope + ':' + memberQuery" v-slot="{ rows }">
        <div v-if="rows.length" class="lab-table-wrap scroll-region" tabindex="0" aria-label="课程名册"><table class="lab-table">
          <thead><tr><th>姓名</th><th>人员编号</th><th>关系</th></tr></thead>
          <tbody><tr v-for="person in rows" :key="person.id"><td>{{ person.name }}</td><td>{{ person.personnel_id }}</td>
            <td>{{ person.active ? '在课' : '历史成员' }}<template v-if="person.account_deleted"> · 账号已删除</template></td></tr></tbody>
        </table></div>
        </PagedList>
        <form v-if="!course.archived" class="lab-form" @submit.prevent="change('/members', 'POST', memberEdit, '成员信息已保存。')">
          <label>学生人员编号<input v-model="memberEdit.personnel_id" required></label>
          <label>成员状态<select v-model="memberEdit.active"><option :value="true">加入课程</option><option :value="false">结束成员关系</option></select></label>
          <label>原因<input v-model="memberEdit.reason" required></label>
          <button class="primary lab-inline" :disabled="busy">保存成员变更</button>
        </form>
      </template>
      <template v-else>
        <form v-if="!course.archived" class="lab-form" @submit.prevent="change('', 'PUT', settings, '课程设置已保存。')">
          <label>课程名称<input v-model="settings.name" required></label>
          <label>课程简介<textarea v-model="settings.description"></textarea></label>
          <label>加入方式<select v-model="settings.join_mode"><option v-for="(label, key) in joinLabels" :key="key" :value="key">{{ label }}</option></select></label>
          <label v-if="settings.join_mode === 'code'" class="lab-check"><input v-model="settings.renew_code" type="checkbox">生成新课程码</label>
          <p class="lab-note">课程编号 {{ course.code }}，导入名册时可使用。</p>
          <p v-if="course.join_code" class="lab-note">现用课程码 {{ course.join_code }}</p>
          <button class="primary lab-inline" :disabled="busy">保存课程设置</button>
        </form>
        <form v-if="!course.archived" class="lab-form" @submit.prevent="change('/archive', 'POST', { reason: archiveReason }, '课程已结课。')">
          <h2>结课确认</h2>
          <p>实验草稿 {{ unfinished.drafts }} 个 · 待交 {{ unfinished.owed }} 份 · 待批 {{ unfinished.pending }} 份 ·
            退回 {{ unfinished.returned }} 份（重交逾期 {{ unfinished.overdue }} 份）。</p>
          <label>结课原因<input v-model="archiveReason" required></label>
          <button class="secondary" :disabled="busy">确认结课</button>
        </form>
        <ConfirmAction v-if="course.can_delete" label="删除空课程"
          :message="'删除「' + course.name + '」及其课程码？'" :busy="busy" @confirm="removeCourse" />
        <p v-else class="lab-note">{{ deletionExplanation }}</p>
      </template>
    </template>
    <p v-else-if="busy" class="lab-note">正在载入课程…</p>
    <button v-else class="secondary" @click="run(reload)">重新加载</button>
  </section>
</template>
