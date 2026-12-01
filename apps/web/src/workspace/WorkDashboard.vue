<script setup>
import PagedList from './PagedList.vue'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ArrowRight, Bell, BookOpen, CalendarDays, ChevronRight, CircleCheck, ClipboardList, RotateCw } from 'lucide-vue-next'
import { lab } from '../labs/labApi.js'
import { useLabAction } from '../labs/useLabAction.js'
import CampusPhoto from './CampusPhoto.vue'
import LabSchematic from './LabSchematic.vue'
import WorkItem from './WorkItem.vue'
import { deadlineLabel, isToday, summaries, todayLabel } from './workItems.js'

const props = defineProps({ role: String, user: String })
const emit = defineEmits(['open', 'navigate', 'notice', 'expired'])
const { run, busy, error } = useLabAction(() => emit('expired'))
const data = ref(null)
const filter = ref('')
const schedule = ref('next')
const compactScreen = window.matchMedia('(max-width: 640px)')
const compact = ref(compactScreen.matches)
const activePane = ref('actions')
const initialActions = computed(() => compact.value ? 3 : 5)
const initialMeetings = computed(() => compact.value ? 3 : 4)
const INITIAL_COURSES = 4
const teacher = computed(() => props.role === 'teacher')
const stats = computed(() => summaries[props.role].map((option) => ({
  ...option,
  number: option.target === 'notices' ? data.value?.unread :
    option.target === 'courses' ? data.value?.courses.length :
    data.value?.actions.reduce((total, item) => total + (option.kinds.includes(item.kind) ? item.count ?? 1 : 0), 0),
})))
const actionList = computed(() => (data.value?.actions ?? []).filter((item) =>
  !filter.value || stats.value.find((group) => group.label === filter.value)?.kinds.includes(item.kind)))
const agenda = computed(() => (data.value?.meetings ?? []).filter((item) => schedule.value !== 'today' || isToday(item.at)))

function load() {
  return run(async () => { data.value = await lab('/dashboard/' + props.role) })
}
function choose(option) {
  if (option.target) return emit('navigate', option.target)
  activePane.value = 'actions'
  filter.value = filter.value === option.label ? '' : option.label
}
function chooseSchedule(value) {
  schedule.value = value
}
function open(item) {
  emit('open', { ...item, courses: data.value.courses })
}

function resize(event) { compact.value = event.matches }
onMounted(() => { compactScreen.addEventListener('change', resize); load() })
onBeforeUnmount(() => compactScreen.removeEventListener('change', resize))
</script>

<template>
  <section class="work-dashboard" aria-labelledby="work-title" :aria-busy="busy">
    <header class="work-banner">
      <CampusPhoto :scene="teacher ? 'teacher' : 'student'">
        <div class="work-banner__layout">
          <div class="work-banner__copy">
            <p class="work-banner__date"><CalendarDays :size="16" aria-hidden="true" />{{ todayLabel() }}</p>
            <h1 id="work-title">{{ teacher ? '教学工作台' : '学习工作台' }}</h1>
            <p class="work-banner__greeting">{{ user }}，你好</p>
            <button class="work-banner__button" type="button" @click="emit('navigate', 'courses')">
              {{ teacher ? '查看教学课程' : '查看我的课程' }} <ArrowRight :size="16" aria-hidden="true" />
            </button>
          </div>
          <LabSchematic variant="cover" />
        </div>
      </CampusPhoto>
    </header>

    <div v-if="error" class="work-panel work-message" role="alert">
      <p>{{ error }}</p><button class="secondary" type="button" @click="load">重新加载</button>
    </div>
    <p v-else-if="!data" class="work-panel work-message" role="status">正在读取课程安排…</p>

    <template v-if="data">
      <div class="work-summary" aria-label="事项概览">
        <button v-for="option in stats" :key="option.label" class="work-stat" type="button"
          :aria-pressed="option.kinds ? filter === option.label : undefined" @click="choose(option)">
          <span class="work-icon" :data-tone="option.tone"><component :is="option.icon" :size="18" aria-hidden="true" /></span>
          <span><span class="work-stat__label">{{ option.label }}</span><strong>{{ option.number }}</strong></span>
          <ChevronRight class="work-stat__arrow" :size="16" aria-hidden="true" />
        </button>
      </div>
      <nav v-if="compact" class="work-mobile-switch" aria-label="工作台内容">
        <button type="button" :aria-pressed="activePane === 'actions'" @click="activePane = 'actions'"><ClipboardList :size="16" aria-hidden="true" />待办</button>
        <button type="button" :aria-pressed="activePane === 'agenda'" @click="activePane = 'agenda'"><CalendarDays :size="16" aria-hidden="true" />课次</button>
      </nav>
      <div class="work-columns">
        <section v-if="!compact || activePane === 'actions'" class="work-panel" aria-labelledby="work-actions">
          <div class="work-panel__header">
            <div><h2 id="work-actions"><ClipboardList :size="19" aria-hidden="true" />{{ filter || '待办事项' }}</h2></div>
            <button v-if="filter" class="quiet work-link" type="button" @click="filter = ''">查看全部待办</button>
            <button v-else class="quiet work-link" type="button" aria-label="刷新待办" :disabled="busy" @click="load"><RotateCw :size="16" aria-hidden="true" /></button>
          </div>
          <PagedList :items="actionList" label="待办分页" v-if="actionList.length" :size="initialActions" :reset-key="filter" v-slot="{ rows }">
            <div class="work-items">
              <WorkItem v-for="item in rows" :key="[item.kind, item.course_id, item.task_id, item.meeting_id].join(':')"
                :item="item" @open="open" />
            </div>
          </PagedList>
          <div v-else class="work-empty"><CircleCheck :size="24" aria-hidden="true" /><p>{{ filter ? '暂无此类待办' : '没有待处理的事项' }}</p></div>
        </section>

        <section v-if="!compact || activePane === 'agenda'" class="work-panel" aria-labelledby="work-agenda">
          <div class="work-panel__header">
            <h2 id="work-agenda"><CalendarDays :size="19" aria-hidden="true" />课次安排</h2>
            <div class="work-segment" aria-label="筛选课次">
              <button type="button" :aria-pressed="schedule === 'today'" @click="chooseSchedule('today')">今天</button>
              <button type="button" :aria-pressed="schedule === 'next'" @click="chooseSchedule('next')">近期</button>
            </div>
          </div>
          <PagedList :items="agenda" label="课次安排分页" v-if="agenda.length" :size="initialMeetings" :reset-key="schedule" v-slot="{ rows }">
            <div class="work-items">
              <WorkItem v-for="item in rows" :key="item.meeting_id" :item="item" @open="open" />
            </div>
          </PagedList>
          <div v-else class="work-empty"><CalendarDays :size="24" aria-hidden="true" /><p>{{ schedule === 'today' ? '今天没有实验课' : '暂无已安排的实验课' }}</p></div>
        </section>
      </div>

      <div v-if="compact" class="work-mobile-links" aria-label="课程和消息">
        <button type="button" @click="emit('navigate', 'courses')"><BookOpen :size="16" aria-hidden="true" />{{ teacher ? '教学课程' : '我的课程' }}<ChevronRight :size="15" aria-hidden="true" /></button>
        <button type="button" @click="emit('navigate', 'notices')"><Bell :size="16" aria-hidden="true" />课程消息<span v-if="data.unread" class="work-unread">{{ data.unread }}</span><ChevronRight :size="15" aria-hidden="true" /></button>
      </div>
      <div v-else class="work-columns">
        <section class="work-panel" aria-labelledby="work-courses">
          <div class="work-panel__header">
            <h2 id="work-courses"><BookOpen :size="19" aria-hidden="true" />{{ teacher ? '教学课程' : '我的课程' }}</h2>
            <button class="quiet work-link" type="button" @click="emit('navigate', 'courses')">全部课程 <ArrowRight :size="15" aria-hidden="true" /></button>
          </div>
          <div v-if="data.courses.length" class="work-items">
            <button v-for="course in data.courses.slice(0, INITIAL_COURSES)" :key="course.id" type="button" class="work-item"
              @click="open({ course_id: course.id })">
              <span class="work-icon" data-tone="blue"><BookOpen :size="18" aria-hidden="true" /></span>
              <span class="work-item__text"><strong>{{ course.name }}</strong><small>{{ course.term }} · {{ teacher ? course.member_count + ' 位学生' : course.teacher_name }}</small></span>
              <ChevronRight class="work-item__arrow" :size="16" aria-hidden="true" />
            </button>
          </div>
          <div v-else class="work-empty"><BookOpen :size="24" aria-hidden="true" /><p>{{ teacher ? '创建一门课程后即可安排实验' : '加入课程后即可查看实验安排' }}</p></div>
        </section>

        <section class="work-panel" aria-labelledby="work-notices">
          <div class="work-panel__header">
            <h2 id="work-notices"><Bell :size="19" aria-hidden="true" />课程消息 <span v-if="data.unread" class="work-unread">{{ data.unread }} 条未读</span></h2>
            <button class="quiet work-link" type="button" @click="emit('navigate', 'notices')">全部消息 <ArrowRight :size="15" aria-hidden="true" /></button>
          </div>
          <div v-if="data.notices.length" class="work-items">
            <button v-for="notice in data.notices" :key="notice.id" type="button" class="work-item" @click="emit('notice', notice.id)">
              <span class="work-item__text"><strong>{{ notice.message }}</strong><small>{{ deadlineLabel(notice.at) }}</small></span>
              <span v-if="!notice.read" class="work-dot"><span class="sr-only">未读</span></span>
              <ChevronRight class="work-item__arrow" :size="16" aria-hidden="true" />
            </button>
          </div>
          <div v-else class="work-empty"><Bell :size="24" aria-hidden="true" /><p>暂无课程消息</p></div>
        </section>
      </div>
    </template>
  </section>
</template>
