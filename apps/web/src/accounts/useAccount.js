import { computed, onMounted, ref } from 'vue'
import { auth } from '../api/auth.js'

const messages = {
  INVALID_CREDENTIALS: '登录账号或密码有误。',
  ACCOUNT_DISABLED: '此账号已停用，请联系管理员。',
  SESSION_EXPIRED: '登录已失效，请重新登录。',
  INVALID_INPUT: '请输入有效的电话号码，或清空后保存。',
  PASSWORD_UNCHANGED: '请使用与原密码不同的新密码。',
  NETWORK_UNAVAILABLE: '当前无法连接业务服务，请稍后重试。',
  DATABASE_UNAVAILABLE: '当前无法读取账号，请检查服务和数据库。',
  INVALID_ORIGIN: '请通过配置的浏览器入口访问系统。',
  REQUEST_FAILED: '操作未完成，请检查输入后重试。',
}

export const roles = {
  student: { label: '学生', title: '我的实验' },
  teacher: { label: '教师', title: '教学工作台' },
  admin: { label: '管理员', title: '教学数据管理' },
}

export function useAccount(onSessionEnd = () => {}) {
  const account = ref(null)
  const role = ref(null)
  const changeRequested = ref(false)
  const loading = ref(true)
  const busy = ref(false)
  const message = ref('')
  const page = computed(() => {
    if (loading.value) return 'loading'
    if (!account.value) return 'login'
    if (account.value.must_change_password || changeRequested.value) return 'password'
    return role.value ? 'workspace' : 'roles'
  })

  function setAccount(next, keepRole = false) {
    account.value = next
    if (keepRole && next?.roles.includes(role.value)) return
    role.value = next?.roles.length === 1 ? next.roles[0] : null
  }

  function showError(error, isPasswordChange = false) {
    if (error.code === 'SESSION_EXPIRED') {
      onSessionEnd('session-expired')
      setAccount(null)
      changeRequested.value = false
    }
    if (error.code === 'PASSWORD_TOO_SHORT') {
      message.value = '新密码至少需要 ' + error.detail.min_length + ' 个字符。'
    } else if (isPasswordChange && error.code === 'INVALID_CREDENTIALS') {
      message.value = '当前密码有误。'
    } else {
      message.value = messages[error.code] ?? messages.REQUEST_FAILED
    }
  }

  async function run(action, isPasswordChange = false) {
    if (busy.value) return false
    busy.value = true
    message.value = ''
    try {
      await action()
      return true
    } catch (error) {
      showError(error, isPasswordChange)
      return false
    } finally {
      busy.value = false
    }
  }

  onMounted(async () => {
    try {
      setAccount(await auth.current())
    } catch (error) {
      if (error.code === 'SESSION_EXPIRED') onSessionEnd('session-expired')
      else showError(error)
    } finally {
      loading.value = false
    }
  })

  const expireSession = () => showError({ code: 'SESSION_EXPIRED' })
  const signIn = (loginName, password) => run(async () => {
    const response = await auth.signIn(loginName, password)
    setAccount(response.account)
  })
  const updatePassword = (current, next) => run(async () => {
    const response = await auth.changePassword(current, next)
    setAccount(response.account, true)
    changeRequested.value = false
  }, true)
  const savePhone = (number) => run(async () => { setAccount(await auth.savePhone(number), true) })
  const signOut = () => run(async () => {
    await auth.signOut()
    onSessionEnd('signed-out')
    setAccount(null)
    changeRequested.value = false
  })
  const selectRole = (next) => {
    if (account.value?.roles.includes(next)) {
      role.value = next
      message.value = ''
    }
  }
  const beginPasswordChange = () => {
    changeRequested.value = true
    message.value = ''
  }
  const cancelPasswordChange = () => {
    changeRequested.value = false
    message.value = ''
  }
  const showRolePicker = () => {
    role.value = null
    message.value = ''
  }

  return {
    account, role, busy, message, page, signIn, updatePassword, signOut, selectRole,
    beginPasswordChange, cancelPasswordChange, showRolePicker, expireSession, savePhone,
  }
}
