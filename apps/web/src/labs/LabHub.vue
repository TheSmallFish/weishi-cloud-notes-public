<script setup>
import { ChevronLeft } from 'lucide-vue-next'
import FeedbackMessage from '../workspace/FeedbackMessage.vue'
import PagedList from '../workspace/PagedList.vue'
import SectionTabs from '../workspace/SectionTabs.vue'
import { computed, nextTick, onMounted, ref } from 'vue'
import CourseDesk from './CourseDesk.vue'
import TaskDesk from './TaskDesk.vue'
import VersionDesk from './VersionDesk.vue'
import { at, lab } from './labApi.js'
import { useLabAction } from './useLabAction.js'

const props = defineProps({
  selection: Object, login: String, courses: Array, backLabel: String,
})
const emit = defineEmits(['back', 'expired'])
const { run, busy, error } = useLabAction(() => emit('expired'))
const courseId = ref(props.selection.course ?? null)
const mode = ref(props.selection.mode)
const notices = ref([])
const noticeSection = ref('unread')
const noticeHeading = ref(null)
const readDialog = ref(null)
const pendingNotice = ref(null)
const unread = computed(() => notices.value.filter(row => !row.read))
const noticeSections = computed(() => [
  { id: 'unread', label: '未读 ' + unread.value.length },
  { id: 'read', label: '已读 ' + (notices.value.length - unread.value.length) },
])
const visibleNotices = computed(() => noticeSection.value === 'read'
  ? notices.value.filter(row => row.read)
  : unread.value)
const course = ref(null)
const taskId = ref(null)
const taskDesk = ref(null)
const versionId = ref(null)
const taskTab = ref('overview')
const courseTab = ref(props.selection.task ? 'tasks' : props.selection.tab || 'tasks')
const activeMeeting = ref(null)
const reviewFilter = ref('')
const returnLabel = computed(() => {
  if (versionId.value) return '返回实验'
  if (taskId.value) return '返回课程'
  if (props.selection.mode === 'notices') return '返回消息'
  return props.backLabel || '返回列表'
})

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
async function saveAsRead(row) {
  if (row.read) return
  await lab('/notices/' + row.id, 'PUT')
  row.read = true
}

async function showNotice(row) {
  await run(async () => {
    await saveAsRead(row)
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
async function askToMarkRead(row) {
  error.value = ''
  pendingNotice.value = row
  await nextTick()
  readDialog.value?.showModal()
}

function clearReadDialog() {
  pendingNotice.value = null
  error.value = ''
}

function markRead() {
  const row = pendingNotice.value
  return run(async () => {
    await saveAsRead(row)
    readDialog.value?.close()
    await nextTick()
    noticeHeading.value?.focus({ preventScroll: true })
  })
}
async function goBack() {
  if (taskDesk.value && !await taskDesk.value.beforeLeave()) return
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
      const selected = notices.value.find(row => row.id === props.selection.notice)
      const showRead = selected?.read ?? (notices.value.length > 0 && unread.value.length === 0)
      noticeSection.value = showRead ? 'read' : 'unread'
      return selected
    }).then((row) => { if (row) showNotice(row) })
  } else if (props.selection.task) {
    showTask(props.selection.task, props.selection.tab || 'overview', props.selection.meeting, props.selection.reviewFilter)
  }
})
</script>

<template>
  <section class="lab-space">
    <div v-if="mode !== 'notices'" class="controls">
      <button class="quiet lab-return" type="button" @click="goBack">
        <ChevronLeft :size="17" aria-hidden="true" />{{ returnLabel }}
      </button>
    </div>
    <FeedbackMessage v-if="!pendingNotice" :message="error" kind="error" @dismiss="error = ''" />
    <p v-if="busy && !pendingNotice" class="lab-note" role="status">正在读取…</p>
    <template v-if="mode === 'notices'">
      <h1 ref="noticeHeading" tabindex="-1">站内消息</h1>
      <SectionTabs class="notice-sections" :items="noticeSections" :active="noticeSection" label="消息分类"
        :disabled="busy" @select="noticeSection = $event" />
      <p v-if="!busy && !visibleNotices.length" class="lab-note">
        {{ noticeSection === 'unread' ? '暂无未读消息。' : '暂无已读消息。' }}
      </p>
      <PagedList :items="visibleNotices" label="课程消息分页" :reset-key="noticeSection" v-slot="{ rows }">
        <article v-for="row in rows" :key="row.id" class="lab-card notice-row">
          <div>
            <strong><span v-if="!row.read" class="work-dot" aria-hidden="true"></span>{{ row.message }}</strong>
            <p class="lab-meta">{{ at(row.created_at) }}</p>
          </div>
          <div class="controls"><button class="secondary" :disabled="busy" @click="showNotice(row)">查看详情</button>
            <button v-if="!row.read" class="quiet" :disabled="busy" @click="askToMarkRead(row)">标为已读</button></div>
        </article>
      </PagedList>
      <dialog ref="readDialog" class="workspace-dialog notice-read-dialog" aria-labelledby="notice-read-title"
        aria-describedby="notice-read-message" @close="clearReadDialog" @cancel="busy && $event.preventDefault()">
        <div class="workspace-dialog__body">
          <h2 id="notice-read-title">确认标为已读？</h2>
          <p id="notice-read-message" class="lab-wrap">{{ pendingNotice?.message }}</p>
          <FeedbackMessage :message="error" kind="error" @dismiss="error = ''" />
          <div class="controls workspace-dialog__actions">
            <button class="secondary" type="button" autofocus :disabled="busy" @click="readDialog.close()">取消</button>
            <button class="primary" type="button" :disabled="busy" @click="markRead">确认已读</button>
          </div>
        </div>
      </dialog>
    </template>
    <VersionDesk v-else-if="versionId && course" :key="versionId" :id="versionId" :teacher="course.teacher" :archived="course.archived"
      @version="showVersion" @expired="emit('expired')" />
    <TaskDesk v-else-if="taskId && course" ref="taskDesk" :key="taskId" :id="taskId" :course="course" :login="login" :initial-tab="taskTab" :meeting="activeMeeting"
      :initial-review-filter="reviewFilter" @version="showVersion" @removed="goBack" @expired="emit('expired')" />
    <CourseDesk v-else-if="courseId" :key="courseId" :id="courseId" :courses="courses" :initial-tab="courseTab" @task="showTask" @removed="emit('back')" @expired="emit('expired')" />
  </section>
</template>

<style scoped>
.notice-row { display: flex; gap: 10px 18px; align-items: center; flex-wrap: wrap; padding: 15px 18px; }
.notice-row > div:first-child { flex: 1 1 300px; min-width: 0; }
.notice-row .work-dot { display: inline-block; vertical-align: middle; margin: 0 8px 3px 0; }
.notice-row .controls { margin: 0; font-size: 14px; }
.notice-sections { width: min(100%, 380px); }
.notice-sections :deep(.workspace-sections button) { flex: 1 1 auto; }
.notice-read-dialog { --workspace-dialog-width: 405px; }
.notice-read-dialog .workspace-dialog__actions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }
.notice-read-dialog .workspace-dialog__actions button { margin: 0; }
</style>
