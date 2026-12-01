<script setup>
import { nextTick, ref } from 'vue'
import FeedbackMessage from '../workspace/FeedbackMessage.vue'
import { useNotice } from '../workspace/useNotice.js'
import { roles } from './useAccount.js'

const props = defineProps({ account: Object, role: String, busy: Boolean, savePhone: Function })
defineEmits(['password', 'switch-role', 'logout'])
const editing = ref(false)
const input = ref(null)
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
async function commitPhone() {
  if (await props.savePhone(number.value)) {
    editing.value = false
    showNotice('电话号码已更新。')
  }
}
async function copyAccount() {
  clearNotice()
  copyError.value = ''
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
    <h1 id="settings-title">我的账号</h1>
    <header class="settings-person">
      <span class="settings-avatar" aria-hidden="true">{{ account.display_name.slice(0, 1) }}</span>
      <div><h2>{{ account.display_name }}</h2><p>{{ roles[role].label }}</p></div>
      <button v-if="account.roles.length > 1" type="button" class="quiet" @click="$emit('switch-role')">切换角色</button>
    </header>
    <section class="settings-group" aria-label="个人信息">
      <div class="settings-row"><span>账号</span><strong>{{ account.login_name }}</strong>
        <button type="button" class="quiet" @click="copyAccount">复制账号</button></div>
      <div class="settings-row"><span>电话号码</span><strong>{{ account.phone_number || '未填写' }}</strong>
        <button type="button" class="quiet" :aria-expanded="editing" @click="editPhone">{{ account.phone_number ? '修改' : '添加' }}</button></div>
      <form v-if="editing" class="settings-phone" @submit.prevent="commitPhone">
        <label for="profile-phone">电话号码（选填）</label>
        <input id="profile-phone" ref="input" v-model="number" type="tel" autocomplete="tel" maxlength="32" :disabled="busy">
        <div class="controls"><button type="submit" class="primary lab-inline" :disabled="busy">保存</button>
          <button type="button" class="secondary" :disabled="busy" @click="editing = false">取消</button></div>
      </form>
    </section>
    <section class="settings-group" aria-label="账号设置">
      <button type="button" class="settings-action" :disabled="busy" @click="$emit('password')">修改密码 <span aria-hidden="true">›</span></button>
      <details class="settings-help">
        <summary>账号帮助</summary>
        <p>忘记密码、账号被停用或姓名有误时，请联系课程管理员。管理员可请另一位有权限的管理员处理。 <a class="lab-link" href="/assets/campus-photo-license.txt" target="_blank" rel="noopener">素材许可</a></p>
      </details>
      <button type="button" class="settings-action" :disabled="busy" @click="$emit('logout')">退出登录 <span aria-hidden="true">›</span></button>
    </section>
    <FeedbackMessage :message="notice" @dismiss="clearNotice" />
    <FeedbackMessage :message="copyError" kind="error" @dismiss="copyError = ''" />
  </section>
</template>

<style scoped>
.my-settings { display: grid; gap: 14px; width: min(100%, 660px); }
.settings-person, .settings-group { border: 1px solid var(--line); border-radius: 13px; background: var(--paper); }
.settings-person { display: flex; align-items: center; gap: 12px; padding: 15px; }
.settings-person > div { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.settings-person p, .settings-help p { color: var(--muted); font-size: 13px; }
.settings-avatar { display: grid; place-items: center; flex: 0 0 auto; width: 44px; height: 44px; background: var(--sky); color: var(--accent); border-radius: 12px; font-weight: 700; }
.settings-row, .settings-action { min-height: 48px; padding: 9px 14px; width: 100%; }
.settings-row { display: grid; grid-template-columns: minmax(64px,auto) minmax(0,1fr) auto; align-items: center; gap: 6px; }
.settings-row strong { text-align: right; font-size: 14px; overflow-wrap: anywhere; }
.settings-row + .settings-row, .settings-help, .settings-help + .settings-action { border-top: 1px solid var(--line); }
.settings-action { display: flex; justify-content: space-between; align-items: center; border: 0; border-radius: 12px; background: none; color: var(--ink); }
.settings-action:hover, .settings-help summary:hover { background: var(--sky); }
.settings-action span { color: var(--accent); font-size: 21px; }
.settings-help summary { cursor: pointer; padding: 12px 14px; }
.settings-help p, .settings-phone { padding: 0 14px 12px; }
.settings-phone .controls { margin-top: 10px; }
</style>
