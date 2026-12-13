<script setup>
import { ref, watch } from 'vue'
import { Eye, EyeOff } from 'lucide-vue-next'
import LaunchScreen from './workspace/LaunchScreen.vue'
import AuthLayout from './accounts/AuthLayout.vue'
import FeedbackMessage from './workspace/FeedbackMessage.vue'
import WorkspaceShell from './workspace/WorkspaceShell.vue'
import { embeddedWorkspace as embedded, nativeWorkspaceAction, workspaceQuery } from './workspace/nativeWorkspace.js'
import { roles, useAccount } from './accounts/useAccount.js'
import './labs/labs.css'

const {
  account, role, busy, message, page, signIn, updatePassword, signOut, selectRole,
  beginPasswordChange, cancelPasswordChange, showRolePicker, expireSession, savePhone,
} = useAccount(nativeWorkspaceAction)
const loginName = ref('')
const password = ref('')
const current = ref('')
const next = ref('')
const repeated = ref('')
const visible = ref(false)
const help = ref(false)
const validation = ref('')
const launching = ref(!embedded)
const requestedRole = embedded ? workspaceQuery.get('role') : null

watch(account, (value) => {
  if (requestedRole && value?.roles.includes(requestedRole) && role.value !== requestedRole) {
    selectRole(requestedRole)
  }
})

function openPassword() {
  if (!nativeWorkspaceAction('change-password')) beginPasswordChange()
}
function switchRole() {
  if (!nativeWorkspaceAction('switch-role')) showRolePicker()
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
  <main v-else class="page" :class="{ embedded, 'workspace-page': page === 'workspace', 'auth-page': !embedded && page !== 'workspace' }">
    <WorkspaceShell v-if="account && role && !account.must_change_password" v-show="page === 'workspace'" :key="role" :account="account" :role="role"
      :busy="busy" :message="message" :save-phone="savePhone" @expired="expireSession" @dismiss="message = ''"
      @password="openPassword" @switch-role="switchRole" @logout="signOut" />

    <AuthLayout v-if="page !== 'workspace'" :embedded="embedded">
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
            <input id="password" placeholder="输入密码" v-model="password" :type="visible ? 'text' : 'password'"
              autocomplete="current-password" required :disabled="busy">
            <button class="quiet" type="button" :aria-pressed="visible"
              :aria-label="visible ? '隐藏密码' : '显示密码'" @click="visible = !visible">
              <component :is="visible ? EyeOff : Eye" :size="19" aria-hidden="true" />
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
