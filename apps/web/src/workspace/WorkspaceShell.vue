<script setup>
import { computed, nextTick, onMounted, onUnmounted, shallowRef } from 'vue'
import { LogOut } from 'lucide-vue-next'
import AccountSettings from '../accounts/AccountSettings.vue'
import { roles } from '../accounts/useAccount.js'
import PeopleWorkspace from '../accounts/PeopleWorkspace.vue'
import CoursesWorkspace from '../courses/CoursesWorkspace.vue'
import AdminLab from '../labs/AdminLab.vue'
import LabHub from '../labs/LabHub.vue'
import FeedbackMessage from './FeedbackMessage.vue'
import AdminDashboard from './AdminDashboard.vue'
import WorkDashboard from './WorkDashboard.vue'
import WorkspaceBrand from './WorkspaceBrand.vue'
import WorkspaceNav from './WorkspaceNav.vue'
import { embeddedWorkspace, nativeDesktopWorkspace, workspaceQuery } from './nativeWorkspace.js'

const props = defineProps({ account: Object, role: String, busy: Boolean, savePhone: Function, message: String })
const emit = defineEmits(['expired', 'password', 'switch-role', 'logout', 'dismiss'])

function entryView() {
  if (!embeddedWorkspace) return { tab: 'dashboard' }
  const section = workspaceQuery.get('section')
  if (section === 'account') return { tab: 'account' }
  if (props.role === 'admin' && section === 'admin') {
    return { tab: 'admin-lab', batch: Number(workspaceQuery.get('batch')) || null }
  }
  if (props.role !== 'admin') {
    if (section === 'notices') return { tab: 'notices', selection: { mode: 'notices', notice: null } }
    const course = Number(workspaceQuery.get('course'))
    if (course) return { tab: 'lab', from: 'courses', selection: { mode: 'course', course } }
  }
  return { tab: 'dashboard' }
}

const firstView = entryView()
const view = shallowRef(firstView)
const courseOptions = shallowRef([])
const historyOwner = performance.timeOrigin + performance.now()
let depth = 0
let courseScrollTop = 0
const coursesActive = computed(() => view.value.tab === 'courses')
const coursesInBackground = computed(() => view.value.tab === 'lab' && view.value.from === 'courses')
const activeTab = computed(() => view.value.tab === 'lab' ? 'courses' : view.value.tab)
const pageTitle = computed(() => ({
  dashboard: '工作台', courses: props.role === 'teacher' ? '教学课程' : '我的课程',
  lab: '实验工作区', notices: '消息', account: '我的账号', people: '人员管理', 'admin-lab': '导入与模板',
})[view.value.tab])
const labKey = computed(() => JSON.stringify(view.value))

function display(destination) {
  const top = destination.tab === 'courses' && coursesInBackground.value ? courseScrollTop : 0
  view.value = destination
  nextTick(() => window.scrollTo(0, top))
}
function restore(event) {
  if (event.state?.workspaceOwner === historyOwner) {
    depth = event.state.depth
    display(event.state.view)
  } else {
    depth = 0
    display(firstView)
    history.replaceState({ workspaceOwner: historyOwner, depth, view: firstView }, '')
  }
}
function open(destination) {
  if (JSON.stringify(view.value) === JSON.stringify(destination)) return
  depth += 1
  history.pushState({ workspaceOwner: historyOwner, depth, view: destination }, '')
  display(destination)
}
function openPeople(filter = '') {
  open({ tab: 'people', filter })
}
function openImports(batch = null) {
  open({ tab: 'admin-lab', batch })
}
function openNotices(notice = null) {
  open({ tab: 'notices', selection: { mode: 'notices', notice } })
}
function navigate(tab) {
  if (tab === 'people') openPeople()
  else if (tab === 'admin-lab') openImports()
  else if (tab === 'notices') openNotices()
  else open({ tab })
}
function enterCourse({ id, courses }) {
  courseScrollTop = window.scrollY
  courseOptions.value = courses
  open({ tab: 'lab', from: 'courses', selection: { mode: 'course', course: id } })
}
function openWork(item) {
  courseOptions.value = item.courses
  open({
    tab: 'lab', from: 'dashboard',
    selection: {
      mode: 'course', course: item.course_id, task: item.task_id,
      tab: item.tab, meeting: item.meeting_id, reviewFilter: item.review_filter,
    },
  })
}
function backFromDetails() {
  if (depth > 0) history.back()
  else {
    const target = { tab: view.value.from || 'courses' }
    history.replaceState({ workspaceOwner: historyOwner, depth, view: target }, '')
    display(target)
  }
}

onMounted(() => {
  history.replaceState({ workspaceOwner: historyOwner, depth, view: firstView }, '')
  window.addEventListener('popstate', restore)
})
onUnmounted(() => window.removeEventListener('popstate', restore))
</script>

<template>
  <section class="workspace shell" :class="nativeDesktopWorkspace ? 'shell--desktop' : 'shell--adaptive'">
    <WorkspaceNav :role="role" :active="activeTab" @navigate="navigate" />
    <div class="shell-main">
      <header class="workspace-header shell-top">
        <WorkspaceBrand class="shell-brand--compact" />
        <span class="shell-section">{{ pageTitle }}</span>
        <div class="shell-profile">
          <span class="shell-avatar" aria-hidden="true">{{ account.display_name.slice(0, 1) }}</span>
          <div><strong>{{ account.display_name }}</strong><small>{{ roles[role].label }}</small></div>
          <button v-if="view.tab !== 'account'" class="quiet workspace-sign-out" type="button" :disabled="busy"
            aria-label="退出登录" title="退出登录" @click="emit('logout')">
            <LogOut :size="18" aria-hidden="true" />
          </button>
        </div>
      </header>
      <div class="workspace-body">
        <CoursesWorkspace v-if="coursesActive || coursesInBackground" v-show="coursesActive" :role="role" :active="coursesActive"
          @session-expired="emit('expired')" @open="enterCourse" />
        <template v-if="view.tab === 'dashboard'">
          <AdminDashboard v-if="role === 'admin'" :user="account.display_name"
            @people="openPeople" @imports="openImports" @expired="emit('expired')" />
          <WorkDashboard v-else :role="role" :user="account.display_name"
            @navigate="navigate" @open="openWork" @notice="openNotices" @expired="emit('expired')" />
        </template>
        <PeopleWorkspace v-else-if="view.tab === 'people'" :key="view.filter" :initial-role="view.filter"
          :own-login="account.login_name" @session-expired="emit('expired')" />
        <LabHub v-else-if="view.tab === 'lab' || view.tab === 'notices'" :key="labKey" :login="account.login_name"
          :selection="view.selection" :courses="courseOptions"
          :back-label="view.from === 'dashboard' ? '返回工作台' : '返回课程列表'"
          @back="backFromDetails" @expired="emit('expired')" />
        <AdminLab v-else-if="view.tab === 'admin-lab'" :key="view.batch" :initial-batch="view.batch" @expired="emit('expired')" />
        <template v-else-if="view.tab === 'account'">
          <AccountSettings :account="account" :role="role" :busy="busy" :save-phone="savePhone"
            @password="emit('password')" @switch-role="emit('switch-role')" @logout="emit('logout')" />
          <FeedbackMessage :message="message" kind="error" @dismiss="emit('dismiss')" />
        </template>
      </div>
    </div>
  </section>
</template>
