<script setup>
import { nextTick, ref, onMounted, onUnmounted } from 'vue'
import { Bell, ChevronRight, CircleHelp, Copy, KeyRound, LogOut, UserRound } from 'lucide-vue-next'
import FeedbackMessage from '../workspace/FeedbackMessage.vue'
import { useNotice } from '../workspace/useNotice.js'
import { embeddedWorkspace, nativeWorkspaceAction } from '../workspace/nativeWorkspace.js'
import { roles } from './useAccount.js'

const props = defineProps({ account: Object, role: String, busy: Boolean, savePhone: Function })
defineEmits(['password', 'switch-role', 'logout'])
const reminderState = ref(window.labReminders)
function syncReminders() { reminderState.value = window.labReminders }
onMounted(() => window.addEventListener('labReminders', syncReminders))
onUnmounted(() => window.removeEventListener('labReminders', syncReminders))
const editing = ref(false)
const input = ref(null)
const phoneAction = ref(null)
const number = ref('')
const { notice, showNotice, clearNotice } = useNotice()
const copyError = ref('')

async function editPhone() {
  number.value = props.account.phone_number ?? ''
  clearNotice()
  copyError.value = ''
  editing.value = true
  await nextTick()
  input.value?.focus()
}
async function closePhone() {
  editing.value = false
  await nextTick()
  phoneAction.value?.focus()
}
async function commitPhone() {
  if (await props.savePhone(number.value)) {
    await closePhone()
    showNotice('电话号码已更新。')
  }
}
async function copyAccount() {
  clearNotice()
  copyError.value = ''
  if (nativeWorkspaceAction('copy-account')) return
  try {
    await navigator.clipboard.writeText(props.account.login_name)
    showNotice('账号已复制。')
  } catch {
    copyError.value = '复制失败，可选中账号后手动复制。'
  }
}
</script>

<template>
  <section class="my-settings" aria-labelledby="settings-title">
    <header class="settings-person">
      <span class="settings-avatar" aria-hidden="true">{{ account.display_name.slice(0, 1) }}</span>
      <div class="settings-identity">
        <h1 id="settings-title">{{ account.display_name }}</h1>
        <span>{{ roles[role].label }}</span>
      </div>
      <button v-if="account.roles.length > 1" type="button" class="quiet" @click="$emit('switch-role')">切换角色</button>
    </header>
    <div class="settings-grid">
      <section class="settings-group" aria-labelledby="profile-details">
        <h2 id="profile-details"><UserRound :size="18" aria-hidden="true" />个人信息</h2>
        <div class="settings-row">
          <div><span>账号</span><strong>{{ account.login_name }}</strong></div>
          <button type="button" class="quiet" @click="copyAccount"><Copy :size="14" aria-hidden="true" />复制账号</button>
        </div>
        <div class="settings-row">
          <div><span>电话号码</span><strong>{{ account.phone_number || '未填写' }}</strong></div>
          <button ref="phoneAction" type="button" class="quiet" :disabled="busy" :aria-expanded="editing"
            @click="editing ? closePhone() : editPhone()">{{ account.phone_number ? '修改' : '添加' }}</button>
        </div>
        <form v-if="editing" class="settings-phone" @submit.prevent="commitPhone">
          <label for="profile-phone">电话号码（选填）</label>
          <input id="profile-phone" ref="input" v-model="number" type="tel" autocomplete="tel" maxlength="32" :disabled="busy">
          <div class="controls"><button type="submit" class="primary lab-inline" :disabled="busy">保存</button>
            <button type="button" class="secondary" :disabled="busy" @click="closePhone">取消</button></div>
        </form>
      </section>
      <section class="settings-group" aria-labelledby="profile-access">
        <h2 id="profile-access"><KeyRound :size="18" aria-hidden="true" />账号与安全</h2>
        <button type="button" class="settings-action" :disabled="busy" @click="$emit('password')">
          <KeyRound :size="16" aria-hidden="true" />修改密码 <ChevronRight :size="17" aria-hidden="true" class="settings-arrow" />
        </button>
        <button v-if="embeddedWorkspace && reminderState && role !== 'admin'" type="button"
          class="settings-action" role="switch" :aria-checked="reminderState === 'on'"
          @click="nativeWorkspaceAction('toggle-reminders')">
          <Bell :size="16" aria-hidden="true" />本机课程提醒
          <span class="settings-arrow">{{ reminderState === 'on' ? '已开启' : '已关闭' }}</span>
        </button>
        <details class="settings-help">
          <summary><CircleHelp :size="16" aria-hidden="true" />账号帮助 <ChevronRight :size="17" aria-hidden="true" class="settings-arrow" /></summary>
          <p>忘记密码、账号被停用或姓名有误时，请联系课程管理员。管理员可请另一位有权限的管理员处理。 <a class="lab-link" href="/assets/campus-photo-license.txt" target="_blank" rel="noopener">素材许可</a></p>
        </details>
        <button type="button" class="settings-action settings-logout" :disabled="busy" @click="$emit('logout')">
          <LogOut :size="16" aria-hidden="true" />退出登录 <ChevronRight :size="17" aria-hidden="true" class="settings-arrow" />
        </button>
      </section>
    </div>
    <FeedbackMessage :message="notice" @dismiss="clearNotice" />
    <FeedbackMessage :message="copyError" kind="error" @dismiss="copyError = ''" />
  </section>
</template>

<style scoped>
.my-settings { display: grid; gap: 16px; width: 100%; }
.settings-person, .settings-group { min-width: 0; border: 1px solid var(--line); border-radius: var(--workspace-radius); box-shadow: var(--workspace-shadow); }
.settings-person {
  display: flex; align-items: center; gap: clamp(12px, 2vw, 22px);
  padding: clamp(16px, 3vw, 32px);
  background: linear-gradient(115deg, #e4efff, #f9fbff 75%);
}
.settings-identity { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.settings-identity h1 { color: var(--navy); font-size: clamp(22px, 3vw, 32px); }
.settings-identity span { display: inline-block; color: var(--accent); margin-top: 4px; font-size: 13px; }
.settings-avatar {
  display: grid; place-items: center; flex: 0 0 auto;
  width: clamp(48px, 6vw, 72px); aspect-ratio: 1;
  background: linear-gradient(145deg, #458bfa, #084397); color: white; border-radius: 50%; font-size: 24px; font-weight: 700;
}
.settings-grid { display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--settings-column-min, 320px)), 1fr)); align-items: start; }
.settings-group { background: var(--paper); padding: 14px clamp(12px, 2vw, 22px); }
.settings-group h2, .settings-action, .settings-help summary {
  display: flex; align-items: center; gap: 9px;
}
.settings-group h2 { color: var(--navy); padding: 3px 4px 9px; }
.settings-group h2 svg, .settings-action svg, .settings-help svg { flex-shrink: 0; color: var(--accent); }
.settings-row, .settings-action, .settings-help summary { min-height: 54px; padding: 7px 4px; }
.settings-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.settings-row > div, .settings-help p { min-width: 0; overflow-wrap: anywhere; }
.settings-row span, .settings-row strong { display: block; }
.settings-row span, .settings-help p { color: var(--muted); font-size: 13px; }
.settings-row strong { font-size: 15px; }
.settings-row .quiet { flex-shrink: 0; display: flex; align-items: center; gap: 5px; min-height: 40px; }
.settings-row + .settings-row, .settings-help, .settings-help + .settings-action { border-top: 1px solid var(--line); }
.settings-action { width: 100%; border: 0; background: none; color: var(--ink); text-align: left; }
.settings-action:hover, .settings-help summary:hover, .settings-row .quiet:hover { background: var(--sky); }
.settings-arrow { margin-left: auto; }
.settings-help[open] .settings-arrow { transform: rotate(90deg); }
.settings-help summary { cursor: pointer; list-style: none; }
.settings-help summary::-webkit-details-marker { display: none; }
.settings-help p, .settings-phone { padding: 0 4px 10px; }
.settings-phone .controls { margin-top: 10px; }
.settings-logout, .settings-logout svg { color: var(--error-text); }
</style>
