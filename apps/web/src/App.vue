<script setup>
import { computed, ref, watch } from 'vue'
import { LogOut } from 'lucide-vue-next'
import LaunchScreen from './workspace/LaunchScreen.vue'
import AuthLayout from './accounts/AuthLayout.vue'
import FeedbackMessage from './workspace/FeedbackMessage.vue'
import AccountSettings from './accounts/AccountSettings.vue'
import AdminDashboard from './workspace/AdminDashboard.vue'
import WorkDashboard from './workspace/WorkDashboard.vue'
import WorkspaceNav from './workspace/WorkspaceNav.vue'
import AdminLab from './labs/AdminLab.vue'
import LabHub from './labs/LabHub.vue'
import './labs/labs.css'
import CoursesWorkspace from './courses/CoursesWorkspace.vue'
import PeopleWorkspace from './accounts/PeopleWorkspace.vue'
import { roles, useAccount } from './accounts/useAccount.js'

const query = new URLSearchParams(location.search)
const embedded = query.get('embedded') === '1'

function notifyNativeSessionExpired() {
  if (embedded && location.pathname === '/workspace' && query.get('native_action') !== 'session-expired') {
    location.replace('/workspace?embedded=1&native_action=session-expired')
  }
}

const {
  account, role, busy, message, page, signIn, updatePassword, signOut, selectRole,
  beginPasswordChange, cancelPasswordChange, showRolePicker, expireSession, savePhone,
} = useAccount(notifyNativeSessionExpired)
const loginName = ref('')
const password = ref('')
const current = ref('')
const next = ref('')
const repeated = ref('')
const visible = ref(false)
const help = ref(false)
const validation = ref('')
const launching = ref(!embedded)
const requestedCourse = Number(query.get('course')) || null
const requestedSection = query.get('section')
const requestedBatch = embedded ? Number(query.get('batch')) || null : null
const requestedRole = query.get('role')
const workspaceTab = ref('')
const peopleRole = ref('')
const importBatch = ref(requestedBatch)
const courseOptions = ref([])
const labSelection = ref({ mode: 'course', course: requestedCourse })
const labBack = ref('courses')
const topLabel = computed(() => ({
  dashboard: '工作台', courses: role.value === 'teacher' ? '教学课程' : '我的课程', lab: '实验工作区',
  notices: '消息', account: '我的账号', people: '人员管理', 'admin-lab': '导入与模板',
})[workspaceTab.value])

watch(account, (value) => {
  if (embedded && requestedRole && value?.roles.includes(requestedRole) && role.value !== requestedRole) {
    selectRole(requestedRole)
  }
})
watch(role, (nextRole) => {
  workspaceTab.value = 'dashboard'
  peopleRole.value = ''
  importBatch.value = requestedBatch
  if (!embedded) return
  if (requestedSection === 'admin' && nextRole === 'admin') workspaceTab.value = 'admin-lab'
  if (requestedSection === 'notices' && nextRole) showNotices()
  else if (requestedCourse && nextRole) workspaceTab.value = 'lab'
})
function enterCourse({ id, courses }) {
  labBack.value = 'courses'
  labSelection.value = { mode: 'course', course: id }
  courseOptions.value = courses
  workspaceTab.value = 'lab'
  window.scrollTo(0, 0)
}
function openPeople(filter = '') {
  navigate('people')
  peopleRole.value = filter
}
function openImports(batch = null) {
  navigate('admin-lab')
  importBatch.value = batch
}
function navigate(section) {
  if (section === 'notices') return showNotices()
  if (section === 'people') peopleRole.value = ''
  if (section === 'admin-lab') importBatch.value = requestedBatch
  workspaceTab.value = section
  window.scrollTo(0, 0)
}
function openWork(item) {
  labBack.value = 'dashboard'
  courseOptions.value = item.courses
  labSelection.value = { mode: 'course', course: item.course_id, task: item.task_id, tab: item.tab, meeting: item.meeting_id, reviewFilter: item.review_filter }
  workspaceTab.value = 'lab'
  window.scrollTo(0, 0)
}
function showNotices(notice = null) {
  labBack.value = workspaceTab.value === 'dashboard' ? 'dashboard' : 'courses'
  labSelection.value = { mode: 'notices', notice }
  workspaceTab.value = 'notices'
  window.scrollTo(0, 0)
}

watch(page, () => {
  password.value = ''
  current.value = ''
  next.value = ''
  repeated.value = ''
  visible.value = false
  help.value = false
  validation.value = ''
})

function submitLogin() {
  validation.value = ''
  return signIn(loginName.value.trim(), password.value)
}

function submitPassword() {
  validation.value = ''
  if (next.value !== repeated.value) {
    message.value = ''
    validation.value = '两次输入的新密码不一致。'
    return
  }
  return updatePassword(current.value, next.value)
}
</script>

<template>
  <LaunchScreen v-if="launching" @finished="launching = false" />
  <main v-else class="page" :class="{ embedded, 'auth-page': !embedded && page !== 'workspace' }">
    <section v-if="page === 'workspace'" class="workspace shell">
      <WorkspaceNav v-if="!embedded" :role="role" :active="workspaceTab" @navigate="navigate" />
      <div class="shell-main">
        <header v-if="!embedded" class="workspace-header shell-top">
          <span>{{ topLabel }}</span>
          <div class="shell-profile">
            <span class="shell-avatar" aria-hidden="true">{{ account.display_name.slice(0, 1) }}</span>
            <div><strong>{{ account.display_name }}</strong><small>{{ roles[role].label }}</small></div>
            <button v-if="workspaceTab !== 'account'" class="quiet workspace-sign-out" type="button" :disabled="busy" aria-label="退出登录" title="退出登录" @click="signOut">
              <LogOut :size="18" aria-hidden="true" />
            </button>
          </div>
        </header>
        <div v-if="embedded && requestedSection === 'dashboard' && workspaceTab === 'courses'" class="embedded-toolbar">
          <button class="quiet lab-return" type="button" @click="navigate('dashboard')">返回工作台</button>
        </div>
        <div v-if="workspaceTab === 'dashboard'" class="workspace-body">
          <AdminDashboard v-if="role === 'admin'" :user="account.display_name"
            @people="openPeople" @imports="openImports" @expired="expireSession" />
          <WorkDashboard v-else :key="role" :role="role" :user="account.display_name"
            @navigate="navigate" @open="openWork" @notice="showNotices" @expired="expireSession" />
        </div>
        <div v-else-if="role === 'admin' && workspaceTab === 'people'" class="workspace-body">
          <PeopleWorkspace :key="peopleRole" :initial-role="peopleRole" :own-login="account.login_name" @session-expired="expireSession" />
        </div>
        <div v-else-if="role !== 'admin' && workspaceTab === 'courses'" class="workspace-body">
          <CoursesWorkspace :key="role" :role="role" @session-expired="expireSession" @open="enterCourse" />
        </div>
        <div v-else-if="workspaceTab === 'lab' || workspaceTab === 'notices'" class="workspace-body">
          <LabHub :key="[workspaceTab, labSelection.course, labSelection.task, labSelection.notice].join(':')"
            :login="account.login_name" :selection="labSelection" :embedded="embedded"
            :courses="courseOptions" :back-label="labBack === 'dashboard' ? '返回工作台' : '返回课程列表'"
            :show-back="!embedded || requestedSection === 'dashboard'" @back="navigate(labBack)" @expired="expireSession" />
        </div>
        <div v-else-if="role === 'admin' && workspaceTab === 'admin-lab'" class="workspace-body">
          <AdminLab :key="importBatch" :initial-batch="importBatch" @expired="expireSession" />
        </div>
        <div v-else class="workspace-body">
          <AccountSettings :account="account" :role="role" :busy="busy" :save-phone="savePhone"
            @password="beginPasswordChange" @switch-role="showRolePicker" @logout="signOut" />
          <FeedbackMessage :message="message" kind="error" @dismiss="message = ''" />
        </div>
      </div>
    </section>

    <AuthLayout v-else :embedded="embedded">
      <p v-if="page === 'loading'" class="description" role="status">正在检查登录状态…</p>
      <template v-else-if="page === 'login'">
        <h1>登录</h1>
        <form @submit.prevent="submitLogin">
          <label for="login-name">登录账号</label>
          <input id="login-name" v-model="loginName" placeholder="输入学号或登录账号"
            autocomplete="username" required :disabled="busy">
          <div class="field-heading">
            <label for="password">密码</label>
            <button class="quiet" type="button" :aria-expanded="help" aria-controls="reset-help"
              @click="help = !help">忘记密码</button>
          </div>
          <div class="password-control">
            <input id="password" v-model="password" :type="visible ? 'text' : 'password'"
              autocomplete="current-password" required :disabled="busy">
            <button class="quiet" type="button" :aria-pressed="visible"
              :aria-label="visible ? '隐藏密码' : '显示密码'" @click="visible = !visible">
              {{ visible ? '隐藏' : '显示' }}
            </button>
          </div>
          <p v-show="help" id="reset-help" class="help-note">请联系课程管理员重置密码。</p>
          <button class="primary" type="submit" :disabled="busy">{{ busy ? '正在登录…' : '登录' }}</button>
        </form>
      </template>
      <template v-else-if="page === 'password'">
        <h1>{{ account.must_change_password ? '首次登录修改密码' : '修改密码' }}</h1>
        <p class="description">{{ account.must_change_password ? '设置新密码后进入工作区。' : '保存新密码后，其他设备需要重新登录。' }}</p>
        <form @submit.prevent="submitPassword">
          <template v-if="!account.must_change_password">
            <label for="current-password">当前密码</label>
            <input id="current-password" v-model="current" type="password" autocomplete="current-password" required :disabled="busy">
          </template>
          <label for="new-password">新密码</label>
          <input id="new-password" v-model="next" type="password" autocomplete="new-password" required :disabled="busy">
          <label for="confirm-password">确认密码</label>
          <input id="confirm-password" v-model="repeated" type="password" autocomplete="new-password" required :disabled="busy">
          <button class="primary" type="submit" :disabled="busy">{{ busy ? '正在保存…' : '保存密码' }}</button>
        </form>
        <button v-if="account.must_change_password" class="quiet" type="button" :disabled="busy" @click="signOut">退出登录</button>
        <button v-else class="quiet" type="button" :disabled="busy" @click="cancelPasswordChange">取消</button>
      </template>
      <template v-else>
        <h1>选择工作区</h1>
        <p class="description">请选择本次使用的角色。</p>
        <div class="role-options">
          <button v-for="available in account.roles" :key="available" class="secondary"
            type="button" @click="selectRole(available)">
            {{ roles[available].label }} · {{ roles[available].title }}
          </button>
        </div>
        <p v-if="account.roles.length === 0" class="description">此账号尚未分配角色，请联系管理员。</p>
        <button class="quiet" type="button" :disabled="busy" @click="signOut">退出登录</button>
      </template>
      <FeedbackMessage :message="validation || message" kind="error" @dismiss="validation = ''; message = ''" />
    </AuthLayout>
  </main>
</template>
