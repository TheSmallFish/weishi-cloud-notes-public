<script setup>
import LabEntry from './LabEntry.vue'
import LabState from './LabState.vue'
import FilePicker, { fileTypes } from '../workspace/FilePicker.vue'
import { downloadFile } from '../api/request.js'
import FeedbackMessage from '../workspace/FeedbackMessage.vue'
import PagedList, { TABLE_PAGE_SIZE } from '../workspace/PagedList.vue'
import ConfirmAction from '../workspace/ConfirmAction.vue'
import { computed, onMounted, ref } from 'vue'
import { BookOpen, CalendarCheck, ChartNoAxesColumn, ClipboardCheck, FilePenLine, ListChecks, NotebookPen, Ruler } from 'lucide-vue-next'
import SectionTabs from '../workspace/SectionTabs.vue'
import LabSchematic from '../workspace/LabSchematic.vue'
import DefinitionForm from './DefinitionForm.vue'
import JournalDesk from './JournalDesk.vue'
import MeetingBoard from './MeetingBoard.vue'
import QuizDesk from './QuizDesk.vue'
import ReportDesk from './ReportDesk.vue'
import { at, dateField, iso, lab, labPath, stateLabels, upload } from './labApi.js'
import { useLabAction } from './useLabAction.js'
import { embeddedWorkspace as embedded } from '../workspace/nativeWorkspace.js'

const props = defineProps({ id: Number, course: Object, login: String, initialTab: String, meeting: Number, initialReviewFilter: String })
const emit = defineEmits(['version', 'expired', 'removed'])
const { run, busy, error, status, clearStatus } = useLabAction(() => emit('expired'))
const task = ref(null)
const tab = ref(props.initialTab || 'overview')
const scheduling = ref(false)
const schedule = ref({})
const withdrawing = ref(false)
const reason = ref('')
const participation = ref({ student: null, extension_at: '', exempt: false, reason: '' })
const progress = ref(null)
const exporting = ref(false)
const progressDownload = computed(() => labPath + prefix + '/progress.csv?scope=' + scope.value)
const scope = ref('all')
const queue = ref('')
const queueFilter = ref(props.initialReviewFilter || (props.initialTab === 'review' ? 'needs-review' : ''))
const prefix = '/tasks/' + props.id
const sections = computed(() => [
  { id: 'overview', label: '实验要求', icon: BookOpen }, { id: 'meetings', label: '课次与考勤', icon: CalendarCheck },
  { id: 'quiz', label: '课前小测', icon: ListChecks },
  ...(task.value?.teacher ? [{ id: 'review', label: '批阅队列', icon: ClipboardCheck }] :
    [{ id: 'journal', label: '现场记录', icon: NotebookPen }, { id: 'report', label: '实验报告', icon: FilePenLine }]),
  { id: 'progress', label: '进度', icon: ChartNoAxesColumn },
])
const canEdit = computed(() => task.value?.teacher && !task.value.archived)
const participants = computed(() => props.course.members.filter((person) => task.value?.participants?.includes(person.id)))
const eligibleMembers = computed(() => props.course.members.filter(person => person.active && person.account_enabled !== false))
const assignment = computed(() => task.value?.participant_settings?.[participation.value.student])
const canAdd = computed(() => participation.value.student !== null && !assignment.value)
const reports = computed(() => task.value?.reports?.filter((row) =>
  (!queueFilter.value || row.state === queueFilter.value ||
    (queueFilter.value === 'needs-review' && ['submitted', 'reviewing'].includes(row.state)) ||
    (queueFilter.value === 'overdue-return' && row.return_overdue)) && row.student.includes(queue.value.trim())) ?? [])
const progressLabels = {
  applicable: '适用', owed: '待交', submitted: '待批', reviewing: '批阅中', returned: '退回',
  graded: '已公布', unverified: '考勤待核实', exempt: '免交',
}
const eventLabels = {
  task_published: '发布任务', task_updated: '更正安排', task_withdrawn: '撤销任务', meeting_created: '安排课次',
  meeting_updated: '调整课次', quiz_published: '发布小测', participation: '修改个人安排',
  attendance_updated: '核实考勤', report_returned: '退回报告', grade_published: '公布成绩',
  grade_corrected: '更正成绩', request_decided: '处理申请',
}

const editor = ref(null)

async function refresh() {
  const next = await lab(prefix)
  // An upload can trigger a read before an outstanding draft write completes.
  for (const kind of ['journal', 'report']) {
    if (task.value?.[kind]?.revision > next[kind]?.revision) next[kind] = task.value[kind]
  }
  task.value = next
}

async function beforeLeave() {
  if (!editor.value) return true
  return !editor.value.blocked && await editor.value.flush()
}
defineExpose({ beforeLeave })

function open(key) {
  if (key === tab.value || busy.value) return
  return run(async () => {
    if (!await beforeLeave()) return
    tab.value = key
    if (key === 'progress') await loadProgress()
    if (key === 'review') await refresh()
  })
}
async function loadProgress() {
  progress.value = null
  progress.value = await lab(prefix + '/progress?scope=' + scope.value)
}
async function exportProgress() {
  exporting.value = true
  try {
    await run(() => downloadFile(progressDownload.value, '教学进度.csv'), '已生成教学进度表，请在浏览器下载列表查看。')
  } finally {
    exporting.value = false
  }
}
function mutate(path, method, body, note) {
  return run(async () => {
    await lab(path, method, body)
    await refresh()
  }, note)
}
function removeDraft() {
  return run(async () => {
    await lab(prefix, 'DELETE')
    emit('removed')
  })
}

function publishDraft() {
  return mutate(prefix + '/publish', 'POST', undefined, '已发布实验。')
}
function showSchedule() {
  schedule.value = { due_at: dateField(task.value.due_at), detail: task.value.detail, reason: '' }
  scheduling.value = true
}
function saveSchedule() {
  return mutate(prefix + '/schedule', 'PUT', { ...schedule.value, due_at: iso(schedule.value.due_at) }, '已更新安排。')
}
function loadParticipant() {
  const row = assignment.value
  Object.assign(participation.value, { extension_at: dateField(row?.extension_at), exempt: row?.exempt ?? false, reason: '' })
}
function saveParticipant() {
  const { student, ...body } = participation.value
  const added = canAdd.value
  return run(async () => {
    await lab(prefix + '/participants/' + student, 'PUT', { ...body, extension_at: iso(body.extension_at) })
    await refresh()
    loadParticipant()
  }, added ? '实验已补派，学生会收到通知。' : '已更新个人安排。')
}
function sendFile(file) {
  return run(async () => {
    await upload(prefix + '/materials', file, { kind: 'task' })
    await refresh()
  }, '资料已上传。')
}
onMounted(() => run(refresh))
</script>

<template>
  <section class="lab-space">
    <FeedbackMessage :message="error" kind="error" @dismiss="error = ''" /><FeedbackMessage :message="status" @dismiss="clearStatus" />
    <template v-if="task">
      <header class="lab-context lab-context--experiment">
        <div class="lab-context__main">
          <p class="lab-meta">{{ task.course_name }}</p>
          <h1>{{ task.title }}</h1>
          <p class="lab-meta">报告截止 {{ at(task.effective_due) }}</p>
          <div class="lab-context__tags">
            <LabState prefix="实验" :state="task.status" />
            <span v-if="task.exempt" class="lab-state">免交报告</span>
            <LabState v-else-if="task.report && task.status !== 'withdrawn' && (tab === 'report' || task.report.state !== 'draft')"
              :state="task.report.state" :prefix="task.report.state === 'graded' ? '成绩' : '报告'" />
          </div>
        </div>
        <LabSchematic />
      </header>
      <SectionTabs :items="sections" :active="tab" label="实验操作" :disabled="busy || editor?.blocked" @select="open" />
      <template v-if="tab === 'overview'">
        <template v-if="task.status === 'draft' && canEdit">
          <DefinitionForm :key="task.id + task.title" :initial="task" :members="course.members" :busy="busy"
            @save="body => mutate('/courses/' + task.course_id + '/tasks/' + task.id, 'PUT', body, '草稿已保存。')"
            @cancel="refresh" />
          <div class="controls">
            <button class="primary lab-inline" :disabled="busy" @click="publishDraft">发布已保存草稿</button>
            <ConfirmAction label="删除实验草稿" message="删除此草稿及草稿中上传的实验资料？"
              :busy="busy" @confirm="removeDraft" />
          </div>
        </template>
        <template v-else>
          <p v-if="task.detail" class="lab-wrap">{{ task.detail }}</p>
          <div v-if="task.definition.steps.length || task.definition.fields.length || task.definition.sections.length || task.definition.rubric.length" class="lab-spec">
            <section v-if="task.definition.steps.length" class="lab-card">
              <h3><ListChecks :size="18" aria-hidden="true" />实验步骤</h3>
              <ol class="scroll-region" tabindex="0"><li v-for="(step, index) in task.definition.steps" :key="index">{{ step }}</li></ol>
            </section>
            <section v-if="task.definition.fields.length" class="lab-card">
              <h3><Ruler :size="18" aria-hidden="true" />测量项目</h3>
              <ul class="lab-spec__values scroll-region" tabindex="0">
                <li v-for="item in task.definition.fields" :key="item.key">
                  <span>{{ item.label }}</span><span class="lab-state" v-if="item.unit">{{ item.unit }}</span>
                </li>
              </ul>
            </section>
            <section v-if="task.definition.sections.length" class="lab-card">
              <h3><FilePenLine :size="18" aria-hidden="true" />报告栏目</h3>
              <ul class="lab-spec__values scroll-region" tabindex="0">
                <li v-for="item in task.definition.sections" :key="item.key">{{ item.label }}</li>
              </ul>
            </section>
            <section v-if="task.definition.rubric.length" class="lab-card">
              <h3><ClipboardCheck :size="18" aria-hidden="true" />评分项</h3>
              <ul class="lab-spec__values scroll-region" tabindex="0">
                <li v-for="item in task.definition.rubric" :key="item.key">{{ item.label }} <span class="lab-state">{{ item.max_score }} 分</span></li>
              </ul>
            </section>
          </div>
        </template>
        <section class="lab-inset">
          <h3>实验资料</h3>
          <p v-if="!task.resources.length" class="lab-note">暂无资料。</p>
          <div class="lab-chips scroll-region" role="region" tabindex="0" aria-label="实验资源"><a v-for="item in task.resources" :key="item.id" class="lab-link" :href="labPath + '/materials/' + item.id">{{ item.name }}</a></div>
          <FilePicker v-if="canEdit && task.status !== 'withdrawn'" label="上传 PDF 或图片"
            :accept="fileTypes.documents" :disabled="busy" @select="sendFile" />
        </section>
        <div v-if="canEdit && task.status === 'published'" class="controls">
          <button class="secondary" @click="showSchedule">延期或更正内容</button>
          <button class="quiet" @click="withdrawing = !withdrawing">撤销实验</button>
        </div>
        <form v-if="scheduling" class="lab-form" @submit.prevent="saveSchedule">
          <label>新截止时间<input v-model="schedule.due_at" type="datetime-local" required></label>
          <label>当前说明<textarea v-model="schedule.detail"></textarea></label>
          <label>更正原因<input v-model="schedule.reason" required></label>
          <button class="primary lab-inline" :disabled="busy">保存更正</button>
        </form>
        <form v-if="withdrawing && task.status === 'published'" class="lab-form"
          @submit.prevent="mutate(prefix + '/withdraw', 'POST', { reason }, '实验已撤销。')">
          <label>撤销原因<input v-model="reason" required></label><button class="secondary" :disabled="busy">确认撤销</button>
        </form>
        <details v-if="canEdit && task.status === 'published'" class="lab-inset">
          <summary>管理个人延期、免交报告或补派任务</summary>
          <form class="lab-form" @submit.prevent="saveParticipant">
            <label>在课学生<select v-model="participation.student" :disabled="busy" required @change="loadParticipant"><option :value="null">请选择</option>
              <option v-for="item in eligibleMembers" :key="item.id" :value="item.id">
                {{ item.name }} · {{ item.personnel_id }}（{{ task.participants.includes(item.id) ? '已参加' : '待补派' }}）
              </option></select></label>
            <template v-if="participation.student !== null">
              <p v-if="canAdd" class="lab-note">补派后，学生可以在课程中看到此实验。指定名单的课次可在「课次与考勤」中另行加入。</p>
              <label>个人报告截止<input v-model="participation.extension_at" type="datetime-local"></label>
              <p class="lab-note">常规报告截止 {{ at(task.due_at) }}。填写个人日期后，该生按个人日期提交。清空个人日期可恢复常规截止。退回重交沿用批阅时指定的期限，课次与小测按各自的时间开放。</p>
              <label class="lab-check"><input v-model="participation.exempt" type="checkbox">免交报告</label>
              <label>原因<input v-model="participation.reason" required></label>
              <button class="primary lab-inline" :disabled="busy">{{ canAdd ? '补派实验' : '保存个人安排' }}</button>
            </template>
          </form>
        </details>
        <details v-if="task.history.length" class="lab-inset">
          <summary>实验变更记录</summary>
          <div class="scroll-region scroll-list" tabindex="0" aria-label="实验变更历史">
            <article v-for="(row, index) in task.history" :key="index" class="lab-card">
              <p>{{ eventLabels[row.kind] ?? row.kind }} · {{ at(row.at) }}</p>
              <p v-if="row.payload.reason" class="lab-note">{{ row.payload.reason }}</p>
              <p v-if="row.payload.before?.due_at" class="lab-note">原截止 {{ at(row.payload.before.due_at) }}</p>
              <p v-if="row.payload.before?.place" class="lab-note">原地点 {{ row.payload.before.place }}</p>
              <details v-if="row.payload.before && task.teacher"><summary>查看前后记录</summary>
                <pre class="lab-wrap">{{ JSON.stringify({ 变更前: row.payload.before, 变更后: row.payload.after }, null, 2) }}</pre>
              </details>
            </article>
          </div>
        </details>
      </template>
      <MeetingBoard v-else-if="tab === 'meetings'" :task="task" :members="participants" :meeting="meeting" @refresh="refresh" @expired="emit('expired')" />
      <QuizDesk v-else-if="tab === 'quiz'" :task="task" :tasks="course.tasks" :login="login" @refresh="refresh" @expired="emit('expired')" />
      <JournalDesk v-else-if="tab === 'journal'" ref="editor" :task="task" :login="login"
        @saved="task.journal = $event" @refresh="refresh" @expired="emit('expired')" />
      <ReportDesk v-else-if="tab === 'report'" ref="editor" :task="task" :login="login"
        @saved="task.report = $event" @files="task.report_files = $event"
        @version="emit('version', $event, 'report')" @expired="emit('expired')" />
      <template v-else-if="tab === 'review'">
        <div class="form-line"><label>搜索学生<input v-model="queue"></label>
          <label>报告状态<select v-model="queueFilter">
            <option value="">全部</option><option value="needs-review">待批或批阅中</option><option value="overdue-return">重交逾期</option><option v-for="item in ['submitted','reviewing','returned','graded']" :key="item" :value="item">{{ stateLabels[item] }}</option>
          </select></label>
        </div>
        <p v-if="!reports.length" class="lab-note">没有符合条件的正式报告。</p>
        <PagedList :items="reports" label="批阅队列分页" :reset-key="queue + ':' + queueFilter" v-slot="{ rows }">
          <LabEntry v-for="row in rows" :key="row.id" :title="row.student" :state="row.state"
            action="查看正式报告" @open="emit('version', row.id, 'review')">
            <template v-if="row.return_overdue" #badge><span class="lab-state overdue">重交逾期</span></template>
            <p class="lab-meta">版本 {{ row.number }} · {{ at(row.submitted_at) }}</p>
          </LabEntry>
        </PagedList>
      </template>
      <template v-else>
        <div v-if="task.teacher" class="controls">
          <select aria-label="统计范围" v-model="scope" :disabled="busy || exporting" @change="run(loadProgress)">
            <option value="all">全部参与者</option><option value="active">当前成员</option><option value="historical">历史成员</option>
          </select>
          <a v-if="embedded && progress" class="lab-link" :href="progressDownload">导出同口径 CSV</a>
          <button v-else-if="!embedded" class="secondary" type="button" :disabled="busy || exporting || !progress" @click="exportProgress">
            {{ exporting ? '正在生成 CSV…' : '导出同口径 CSV' }}
          </button>
        </div>
        <p v-if="busy && !progress" class="lab-note" role="status">正在加载进度…</p>
        <button v-else-if="!progress" class="secondary lab-inline" type="button" @click="run(loadProgress)">重新加载进度</button>
        <template v-if="progress">
          <div v-if="task.teacher" class="lab-chips"><span v-for="(label, key) in progressLabels" :key="key" class="lab-state">{{ label }} {{ progress.counts[key] }}</span></div>
          <p class="lab-meta">{{ progress.grade_samples ? '报告均分 ' + progress.average.toFixed(2) + ' · ' + progress.grade_samples + ' 份' : '暂无已公布成绩' }}</p>
          <p v-if="!progress.rows.length" class="lab-note">当前范围暂无进度记录。</p>
          <PagedList :items="progress.rows" :size="TABLE_PAGE_SIZE" label="实验进度分页" :reset-key="scope" v-slot="{ rows }">
            <div :key="rows[0].personnel_id" class="lab-table-wrap scroll-region" tabindex="0" aria-label="实验进度表"><table class="lab-table">
              <thead><tr><th>学生</th><th>考勤</th><th>小测</th><th>报告</th><th>已公布成绩</th></tr></thead>
              <tbody><tr v-for="row in rows" :key="row.personnel_id">
                <td>{{ row.student }}<small v-if="row.historical">（历史）</small></td>
                <td><p v-for="(item, index) in row.attendance" :key="index">{{ item.label }} · {{ stateLabels[item.status] }}</p></td>
                <td>{{ row.quiz_submitted ? '已交' : '未交' }}<template v-if="row.quiz_score !== null"> · {{ row.quiz_score }} 分</template></td>
                <td><LabState :state="row.state" /></td><td>{{ row.score ?? '—' }}</td></tr></tbody>
            </table></div>
          </PagedList>
        </template>
      </template>
    </template>
    <p v-else-if="busy" class="lab-note">正在载入实验…</p>
    <button v-else class="secondary" @click="run(refresh)">重新加载</button>
  </section>
</template>
