<script setup>
import FeedbackMessage from '../workspace/FeedbackMessage.vue'
import PagedList from '../workspace/PagedList.vue'
import { onMounted, ref } from 'vue'
import CourseDesk from './CourseDesk.vue'
import TaskDesk from './TaskDesk.vue'
import VersionDesk from './VersionDesk.vue'
import { at, lab } from './labApi.js'
import { useLabAction } from './useLabAction.js'

const props = defineProps({
  selection: Object, login: String, embedded: Boolean, courses: Array, backLabel: String, showBack: Boolean,
})
const emit = defineEmits(['back', 'expired'])
const { run, busy, error } = useLabAction(() => emit('expired'))
const courseId = ref(props.selection.course ?? null)
const mode = ref(props.selection.mode)
const notices = ref([])
const course = ref(null)
const taskId = ref(null)
const versionId = ref(null)
const taskTab = ref('overview')
const courseTab = ref(props.selection.task ? 'tasks' : props.selection.tab || 'tasks')
const activeMeeting = ref(null)
const reviewFilter = ref('')

async function showTask(id, tab = 'overview', meeting = null, filter = '') {
  await run(async () => {
    course.value = await lab('/courses/' + courseId.value)
    taskId.value = id
    taskTab.value = tab
    activeMeeting.value = meeting
    reviewFilter.value = filter
    versionId.value = null
    mode.value = 'course'
    window.scrollTo(0, 0)
  })
}
async function showNotice(row) {
  await run(async () => {
    if (!row.read) await lab('/notices/' + row.id, 'PUT')
    row.read = true
    courseId.value = row.course_id
    course.value = await lab('/courses/' + row.course_id)
    taskId.value = row.task_id
    reviewFilter.value = ''
    taskTab.value = course.value.teacher && row.version_id ? 'review' : 'overview'
    versionId.value = row.version_id
    mode.value = 'course'
    window.scrollTo(0, 0)
  })
}
function markRead(row) {
  return run(async () => {
    await lab('/notices/' + row.id, 'PUT')
    row.read = true
  })
}
function goBack() {
  if (versionId.value) versionId.value = null
  else if (taskId.value) taskId.value = null
  else if (props.selection.mode === 'notices' && mode.value !== 'notices') mode.value = 'notices'
  else emit('back')
  window.scrollTo(0, 0)
}
function showVersion(id, tab) {
  if (tab) taskTab.value = tab
  versionId.value = id
  window.scrollTo(0, 0)
}
onMounted(() => {
  if (mode.value === 'notices') {
    run(async () => {
      notices.value = await lab('/notices')
      return notices.value.find((row) => row.id === props.selection.notice)
    }).then((row) => { if (row) showNotice(row) })
  } else if (props.selection.task) {
    showTask(props.selection.task, props.selection.tab || 'overview', props.selection.meeting, props.selection.reviewFilter)
  }
})
</script>

<template>
  <section class="lab-space">
    <div v-if="mode !== 'notices' && (taskId || showBack || selection.mode === 'notices')" class="controls">
      <button class="quiet" @click="goBack">{{ versionId ? '返回实验' : taskId ? '返回课程' : selection.mode === 'notices' ? '返回消息' : backLabel || '返回列表' }}</button>
    </div>
    <FeedbackMessage :message="error" kind="error" @dismiss="error = ''" />
    <p v-if="busy" class="lab-note" role="status">正在读取…</p>
    <template v-if="mode === 'notices'">
      <button v-if="showBack && backLabel === '返回工作台'" class="quiet lab-return" @click="goBack">{{ backLabel }}</button>
      <header class="lab-head"><h1>站内消息</h1>
        <span class="lab-state">{{ notices.filter(row => !row.read).length }} 条未读</span></header>
      <p v-if="!notices.length" class="lab-note">暂无消息。</p>
      <PagedList :items="notices" label="课程消息分页" v-slot="{ rows }">
        <article v-for="row in rows" :key="row.id" class="lab-card">
          <div class="lab-head"><strong>{{ row.message }}</strong><span v-if="!row.read" class="lab-state">未读</span></div>
          <p class="lab-meta">{{ at(row.created_at) }}</p>
          <div class="controls"><button class="secondary" :disabled="busy" @click="showNotice(row)">查看详情</button>
            <button v-if="!row.read" class="quiet" :disabled="busy" @click="markRead(row)">标为已读</button></div>
        </article>
      </PagedList>
    </template>
    <VersionDesk v-else-if="versionId && course" :key="versionId" :id="versionId" :teacher="course.teacher" :archived="course.archived"
      @version="showVersion" @expired="emit('expired')" />
    <TaskDesk v-else-if="taskId && course" :key="taskId" :id="taskId" :course="course" :login="login" :initial-tab="taskTab" :meeting="activeMeeting" :initial-review-filter="reviewFilter"
      @version="showVersion" @removed="goBack" @expired="emit('expired')" />
    <CourseDesk v-else-if="courseId" :key="courseId" :id="courseId" :courses="courses" :initial-tab="courseTab" @task="showTask" @removed="emit('back')" @expired="emit('expired')" />
  </section>
</template>
