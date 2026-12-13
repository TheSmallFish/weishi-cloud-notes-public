<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import { people } from '../api/people.js'
import { roles } from './useAccount.js'
import FeedbackMessage from '../workspace/FeedbackMessage.vue'
import { useNotice } from '../workspace/useNotice.js'
import PageControls from '../workspace/PageControls.vue'
import SectionTabs from '../workspace/SectionTabs.vue'

const PEOPLE_PAGE_SIZE = 10
const roleTabs = [{ id: '', label: '全部人员' }, ...Object.entries(roles).map(([id, role]) => ({ id, label: role.label }))]

const props = defineProps({ ownLogin: { type: String, required: true }, initialRole: String })
const emit = defineEmits(['session-expired'])
const rows = ref([])
const busy = ref(false)
const loadError = ref('')
const actionError = ref('')
const draftQuery = ref('')
const draftStatus = ref('')
const query = ref('')
const status = ref('')
const selectedRole = ref(props.initialRole ?? '')
const cursorStack = ref([null])
const nextAfter = ref(null)
const editor = ref(null)
const details = ref(null)
const credential = ref(null)
const history = ref(null)
const { notice: feedback, showNotice: showFeedback, clearNotice: clearFeedback } = useNotice()
const editorLabels = { create: '新增人员', edit: '编辑人员', reset: '重置密码', delete: '删除账号', restore: '恢复账号' }
const editingProfile = computed(() => ['create', 'edit'].includes(editor.value?.mode))

function revealDetails() {
  nextTick(() => {
    details.value?.scrollIntoView({ block: 'nearest' })
    details.value?.focus({ preventScroll: true })
  })
}

const errors = {
  ACCOUNT_MANAGEMENT_FORBIDDEN: '当前账号没有人员维护权限。',
  PASSWORD_CHANGE_REQUIRED: '请先修改初始密码。',
  PERSONNEL_DUPLICATE: '账号已存在，请用搜索框查找。',
  PERSONNEL_NOT_FOUND: '该人员记录已找不到，请刷新列表。',
  PERSONNEL_DELETED: '该账号已删除，请先恢复。',
  PERSONNEL_ACTIVE_COURSES: '该教师仍负责未结课课程。请先移交授课关系或完成结课。',
  OWN_ADMIN_ACCESS: '请保留自己的管理员权限和启用状态。修改自己的密码请使用账号设置。',
  INVALID_INPUT: '请核对必填项和输入长度。',
  DATABASE_UNAVAILABLE: '暂时无法读取人员数据，请稍后重试。',
  NETWORK_UNAVAILABLE: '暂时无法连接业务服务，请稍后重试。',
}

const actionLabels = { create: '新增账号', update: '更新资料、角色或状态', reset_password: '重置密码', delete: '删除账号', restore: '恢复账号' }
const dateFormatter = new Intl.DateTimeFormat('zh-CN', { dateStyle: 'short', timeStyle: 'short' })
const roleNames = (codes) => codes.map((code) => roles[code].label).join('、')
const accountStatus = (account) => account.deleted_at ? '已删除' : account.enabled ? '启用' : '停用'

function describeChange(entry) {
  const { before, after } = entry
  if (!before) return [after.display_name, roleNames(after.roles), accountStatus(after)].join(' · ')
  if (entry.action === 'reset_password') return after.must_change_password ? '下次登录需修改初始密码' : '原会话已撤销'
  return [
    before.display_name !== after.display_name ? '姓名 ' + before.display_name + ' → ' + after.display_name : '',
    roleNames(before.roles) !== roleNames(after.roles) ? '角色 ' + roleNames(before.roles) + ' → ' + roleNames(after.roles) : '',
    accountStatus(before) !== accountStatus(after) ? '状态 ' + accountStatus(before) + ' → ' + accountStatus(after) : '',
  ].filter(Boolean).join(' · ')
}

async function run(action, errorRef) {
  if (busy.value) return
  busy.value = true
  errorRef.value = ''
  try {
    await action()
  } catch (error) {
    if (error.code === 'SESSION_EXPIRED') {
      emit('session-expired')
    } else if (error.code === 'PERSONNEL_DUPLICATE' && error.detail.existing_accounts?.length) {
      const accounts = error.detail.existing_accounts.map(account => account.display_name + '（' + account.login_name + (account.deleted_at ? '，请先恢复账号' : '') + '）')
      errorRef.value = '已有以下账号使用这个标识：' + accounts.join('、') + '。'
    } else {
      errorRef.value = errors[error.code] ?? '操作未完成，请稍后重试。'
    }
  } finally {
    busy.value = false
  }
}

async function fetchPage(search, enabled, cursors, role = selectedRole.value) {
  const response = await people.list({ q: search, enabled, after: cursors.at(-1), role, pageSize: PEOPLE_PAGE_SIZE })
  selectedRole.value = role
  rows.value = response.accounts
  nextAfter.value = response.next_after
  query.value = search
  status.value = enabled
  cursorStack.value = cursors
}

function load(cursors = cursorStack.value) {
  return run(() => fetchPage(query.value, status.value, cursors), loadError)
}

function filterRole(role) {
  return run(() => fetchPage(draftQuery.value.trim(), draftStatus.value, [null], role), loadError)
}

function search() {
  return run(() => fetchPage(draftQuery.value.trim(), draftStatus.value, [null]), loadError)
}

function openEditor(mode, account) {
  actionError.value = ''
  credential.value = null
  history.value = null
  clearFeedback()
  editor.value = {
    mode, source: account,
    login_name: account?.login_name ?? '', display_name: account?.display_name ?? '',
    roles: account ? [...account.roles] : [], enabled: account?.enabled ?? true, reason: '',
  }
  revealDetails()
}

function close() {
  editor.value = null
  history.value = null
  credential.value = null
  actionError.value = ''
}

function save() {
  const form = editor.value
  const body = {
    display_name: form.display_name.trim(), roles: form.roles,
    enabled: form.enabled, reason: form.reason.trim(),
  }
  actionError.value = ''
  if (!body.reason || (editingProfile.value && (!body.display_name || !body.roles.length))) {
    actionError.value = editingProfile.value ? '请填写完整资料、选择角色并填写原因。' : '请填写操作原因。'
    return
  }
  return run(async () => {
    if (form.mode === 'create') {
      credential.value = await people.create({
        ...body, login_name: form.login_name.trim(),
      })
    } else if (form.mode === 'reset') {
      credential.value = await people.reset(form.source.id, body.reason)
    } else if (form.mode === 'edit') {
      await people.update(form.source.id, body)
    } else {
      await people.changeDeletion(form.source.id, form.mode, body.reason)
    }
    showFeedback({
      reset: '密码已重置，原会话已失效。',
      delete: '账号已删除。可在「已删除」中查看或恢复。',
      restore: '账号已恢复为停用，可在人员列表中重新启用。',
    }[form.mode] ?? '人员信息已保存。')
    editor.value = null
    if (credential.value) revealDetails()
    try {
      await fetchPage(query.value, status.value, ['delete', 'restore'].includes(form.mode) ? [null] : cursorStack.value)
    } catch (error) {
      loadError.value = errors[error.code] ?? '列表暂时无法刷新，请重新查询。'
    }
  }, actionError)
}

function showHistory(account, more = false) {
  if (!more) {
    close()
    history.value = { account, entries: [], exhausted: false }
    revealDetails()
  }
  const current = history.value
  return run(async () => {
    const entries = await people.history(account.id, more ? current.entries.at(-1)?.id : undefined)
    current.entries.push(...entries)
    current.exhausted = !entries.length
  }, actionError)
}

onMounted(() => load())
</script>

<template>
  <section class="people" aria-labelledby="people-title">
    <header class="people-heading">
      <h2 id="people-title">人员与角色</h2>
      <button class="primary people-add" type="button" :disabled="busy" @click="openEditor('create')">新增人员</button>
    </header>
    <FeedbackMessage :message="feedback" @dismiss="clearFeedback" />

    <section v-if="credential" ref="details" tabindex="-1" class="people-detail" aria-label="初始密码">
      <h3>初始密码</h3>
      <p>{{ credential.account.login_name }}</p>
      <p><code>{{ credential.initial_password }}</code></p>
      <p class="people-note">请将密码交给本人。{{ credential.account.must_change_password ? '首次登录后须修改密码。' : '登录后可在我的账号中修改密码。' }}</p>
      <button class="secondary" type="button" @click="close">关闭</button>
    </section>

    <form v-if="editor" ref="details" tabindex="-1" class="people-detail" @submit.prevent="save">
      <h3>{{ editorLabels[editor.mode] }}</h3>
      <p v-if="editor.source" class="people-note">{{ editor.source.login_name }}</p>
      <div v-if="editor.mode === 'create'" class="people-fields">
        <label>账号<input v-model="editor.login_name" placeholder="输入学号或学校分配的账号" required autocomplete="off"></label>
      </div>
      <div v-if="editingProfile" class="people-fields">
        <label>姓名<input v-model="editor.display_name" required autocomplete="off"></label>
        <label>状态
          <select v-model="editor.enabled" :disabled="editor.source?.login_name === ownLogin">
            <option :value="true">启用</option><option :value="false">停用</option>
          </select>
        </label>
      </div>
      <fieldset v-if="editingProfile" class="people-roles">
        <legend>角色</legend>
        <label v-for="(role, code) in roles" :key="code">
          <input type="checkbox" :value="code" v-model="editor.roles"
            :disabled="code === 'admin' && editor.source?.login_name === ownLogin">
          {{ role.label }}
        </label>
      </fieldset>
      <p v-else-if="editor.mode === 'reset'" class="people-note">重置后，此账号的现有登录会话将退出。</p>
      <p v-else class="people-note">{{ editor.mode === 'delete' ? '账号将移入「已删除」，现有登录会话将退出，历史教学记录继续保留。' : '恢复后的账号为停用状态，可核对角色后再启用。' }}</p>
      <label>{{ editingProfile ? '维护原因' : editorLabels[editor.mode] + '原因' }}
        <textarea v-model="editor.reason" rows="2" required></textarea>
      </label>
      <div class="controls">
        <button :class="editor.mode === 'delete' ? 'danger' : 'primary people-add'" type="submit" :disabled="busy">
          {{ editingProfile ? '保存人员' : editor.mode === 'reset' ? '生成初始密码' : '确认' + editorLabels[editor.mode] }}
        </button>
        <button class="secondary" type="button" :disabled="busy" @click="close">取消</button>
      </div>
      <FeedbackMessage :message="actionError" kind="error" @dismiss="actionError = ''" />
    </form>

    <section v-if="history" ref="details" tabindex="-1" class="people-detail">
      <header class="people-heading">
        <h3>{{ history.account.display_name }}的维护记录</h3>
        <button class="quiet" type="button" :disabled="busy" @click="close">关闭</button>
      </header>
      <FeedbackMessage v-if="actionError" :message="actionError" kind="error" @dismiss="actionError = ''" />
      <p v-else-if="!busy && !history.entries.length" class="people-note">目前没有维护记录。</p>
      <ol v-else class="people-history scroll-region" tabindex="0" aria-label="维护记录">
        <li v-for="entry in history.entries" :key="entry.id">
          <strong>{{ actionLabels[entry.action] }}</strong>
          <span>{{ entry.actor_login }} · {{ dateFormatter.format(new Date(entry.occurred_at)) }}</span>
          <p>{{ describeChange(entry) }}</p>
          <p>{{ entry.reason }}</p>
        </li>
      </ol>
      <button v-if="history.entries.length && !history.exhausted" class="secondary"
        type="button" :disabled="busy" @click="showHistory(history.account, true)">查看更早记录</button>
    </section>

    <SectionTabs :items="roleTabs" :active="selectedRole" :disabled="busy" label="按角色查看人员" @select="filterRole" />
    <form class="people-search" @submit.prevent="search">
      <label>姓名或账号
        <input v-model="draftQuery" type="search" autocomplete="off">
      </label>
      <label>账号状态
        <select v-model="draftStatus"><option value="">全部</option><option value="true">启用</option><option value="false">停用</option><option value="deleted">已删除</option></select>
      </label>
      <button class="secondary" type="submit" :disabled="busy">查询</button>
    </form>
    <FeedbackMessage :message="loadError" kind="error" @dismiss="loadError = ''" />
    <p v-if="busy" class="people-note" role="status">正在处理…</p>
    <p v-else-if="!rows.length && !loadError" class="people-note">没有符合条件的人员。</p>
    <PageControls v-if="rows.length || cursorStack.length > 1" :page="cursorStack.length" :next="nextAfter !== null"
      :busy="busy" label="人员分页" @previous="load(cursorStack.slice(0, -1))" @next="load([...cursorStack, nextAfter])" />
    <div v-if="rows.length" class="people-table-wrap scroll-region" tabindex="0" aria-label="人员列表">
      <table class="people-table">
        <thead><tr><th scope="col">姓名</th><th scope="col">账号</th><th scope="col">角色</th><th scope="col">状态</th><th scope="col">操作</th></tr></thead>
        <tbody>
          <tr v-for="account in rows" :key="account.id">
            <th scope="row" class="person-name">{{ account.display_name }}</th>
            <td class="person-login">{{ account.login_name }}</td>
            <td class="person-role">{{ roleNames(account.roles) || '待分配' }}</td>
            <td class="person-state"><span class="people-state" :class="{ inactive: !account.enabled }">{{ accountStatus(account) }}</span></td>
            <td class="person-controls">
              <div class="people-actions">
                <template v-if="!account.deleted_at">
                  <button class="quiet" type="button" :disabled="busy" @click="openEditor('edit', account)">编辑</button>
                  <button v-if="account.login_name !== ownLogin" class="quiet" type="button"
                    :disabled="busy" @click="openEditor('reset', account)">重置密码</button>
                  <button v-if="account.login_name !== ownLogin" class="quiet danger-text" type="button"
                    :disabled="busy" @click="openEditor('delete', account)">删除</button>
                </template>
                <button v-else class="quiet" type="button" :disabled="busy" @click="openEditor('restore', account)">恢复</button>
                <button class="quiet" type="button" :disabled="busy" @click="showHistory(account)">记录</button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
.people { display: grid; gap: 16px; container-type: inline-size; }
.people-heading { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
.people-add { width: auto; margin: 0; }
.people-detail { border: 1px solid var(--line); border-left: 4px solid var(--accent); border-radius: 9px; background: var(--paper); padding: 16px; display: grid; gap: 10px; }
.people-detail h3 { margin: 0; font-size: 16px; }
.people-detail code { background: var(--sky); padding: 4px 8px; overflow-wrap: anywhere; }
.people-detail > .secondary { justify-self: start; }
.people-search { display: grid; grid-template-columns: minmax(0, 2fr) minmax(120px, 1fr) auto; align-items: end; gap: 12px; }
.people label { margin: 0; }
.people input:not([type="checkbox"]), .people select, .people textarea { width: 100%; display: block; margin-top: 4px; }
.people select { background: var(--paper); color: var(--ink); border: 1px solid #c4cfde; border-radius: var(--control-radius); padding: 9px 12px; min-height: 45px; font: inherit; }
.people-fields { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.people-roles { margin: 0; padding: 5px 10px 10px; border: 1px solid var(--line); border-radius: 8px; }
.people-roles label { display: inline-flex; align-items: center; margin-right: 15px; font-weight: 500; gap: 4px; }
.people-roles input { width: auto; min-height: auto; }
.people-table-wrap { overflow: auto; border: 1px solid var(--line); border-radius: var(--workspace-radius); background: var(--paper); }
.people-table { width: 100%; min-width: 590px; border-collapse: collapse; text-align: left; font-size: 14px; }
.people-table th, .people-table td { padding: 11px 13px; border-bottom: 1px solid var(--line); vertical-align: middle; overflow-wrap: anywhere; }
.people-table thead th { position: sticky; top: 0; z-index: 1; background: var(--sky); }
.people-table tbody tr:last-child > * { border-bottom: 0; }
.people-table tbody tr:hover { background: var(--canvas); }
.people-actions { display: flex; flex-wrap: wrap; }
.people-state { display: inline-block; padding: 1px 7px; border-radius: 14px; color: #0a6a55; background: #daf7ed; white-space: nowrap; }
.people-state.inactive { color: var(--muted); background: var(--canvas); }
.people-status, .people-note { font-size: 14px; color: var(--muted); }
.people-history { margin: 0; padding-left: 22px; overflow-wrap: anywhere; }
.people-history li { margin-bottom: 9px; }
.people-history span { margin-left: 8px; font-size: 13px; color: var(--muted); }
@container (max-width: 600px) {
  .people-table-wrap { padding: 1px 4px 1px 1px; border: 0; border-radius: 0; background: transparent; }
  .people-table { display: block; min-width: 0; }
  .people-table thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .people-table tbody { display: grid; gap: 9px; }
  .people-table tbody tr {
    display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 5px 10px;
    background: var(--paper); border: 1px solid var(--line); border-radius: var(--workspace-radius); padding: 14px;
  }
  .people-table tbody tr > * { padding: 0; border: 0; }
  .person-name { grid-area: 1 / 1; font-size: 16px; color: var(--navy); }
  .person-login { grid-area: 2 / 1; color: var(--muted); }
  .person-role { grid-area: 3 / 1 / auto / -1; color: var(--muted); }
  .person-state { grid-area: 1 / 2; }
  .person-controls { grid-area: 4 / 1 / auto / -1; }
  .people-actions { gap: 3px 5px; }
  .people-actions button { min-height: 40px; padding-inline: 8px; background: var(--canvas); }
}
@container (max-width: 535px) {
  .people-search { grid-template-columns: minmax(0, 1fr) auto; }
  .people-search label:first-child { grid-column: 1 / -1; }
  .people-fields { grid-template-columns: 1fr; }
}
</style>
