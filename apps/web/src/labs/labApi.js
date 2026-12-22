import { request, uploadFile } from '../api/request.js'

export const labPath = '/api/labs'
const bytesPerKB = 1024
const bytesPerMB = bytesPerKB * bytesPerKB
const sizeFormat = new Intl.NumberFormat('zh-CN')

// Use an exact unit so rounding never overstates the upload limit.
export function fileSize(bytes) {
  if (bytes >= bytesPerMB && bytes % bytesPerMB === 0) return sizeFormat.format(bytes / bytesPerMB) + ' MB'
  if (bytes >= bytesPerKB && bytes % bytesPerKB === 0) return sizeFormat.format(bytes / bytesPerKB) + ' KB'
  return sizeFormat.format(bytes) + ' B'
}

export const lab = (path, method, body) => request(labPath + path, method, body)

export function upload(path, file, query) {
  return uploadFile(labPath + path + '?' + new URLSearchParams({ ...query, name: file.name }), file)
}

export function operationKey() {
  // Secure contexts use the platform UUID generator. The local emulator uses HTTP.
  if (crypto.randomUUID) return crypto.randomUUID()
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  bytes[6] = (bytes[6] & 15) | 64
  bytes[8] = (bytes[8] & 63) | 128
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('')
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join('-')
}

export const at = (value) => value ? new Date(value).toLocaleString('zh-CN', { hour12: false }) : '—'
export const iso = (value) => value ? new Date(value).toISOString() : null

export function dateField(value) {
  if (!value) return ''
  const date = new Date(value)
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16)
}

export const stateLabels = {
  draft: '草稿', published: '已发布', withdrawn: '已撤销', missing: '未提交', submitted: '待批阅',
  reviewing: '批阅中', returned: '需修订', graded: '已公布', exempt: '免交',
  pending: '待处理', approved: '已通过', rejected: '已驳回', present: '已到场',
  absent: '缺席', excused: '请假', late: '迟到', unverified: '待核实',
}
export const attendanceStates = ['present', 'late', 'absent', 'excused']
export const requestLabels = { leave: '请假', checkin: '补签', makeup: '补做', withdrawal: '退课' }
export const joinLabels = { open: '开放选课', code: '凭课程码加入', closed: '暂不开放' }
const errors = {
  NETWORK_UNAVAILABLE: '连接中断，请重试。',
  DATABASE_UNAVAILABLE: '数据库暂时不可用，请稍后重试。',
  SESSION_EXPIRED: '登录已失效，请重新登录。', FORBIDDEN: '当前账号没有该操作权限。',
  INVALID_INPUT: '请检查必填项、格式和长度。', PASSWORD_CHANGE_REQUIRED: '请先更新初始密码。',
  COURSE_HAS_HISTORY: '该课程已有成员、实验或教学记录，可在课程设置中结课。',
  PDF_IN_VERSION: '正式报告已使用此 PDF，原文件将随版本保留。',
  PDF_IN_DRAFT: '报告草稿正在使用此 PDF，请先清除选择并保存草稿。',
  PHOTO_IN_VERSION: '正式报告已引用这张照片，照片将随报告保留。',
  PHOTO_IN_DRAFT: '草稿正在引用这张照片。请先取消引用并保存报告草稿。',
  IMPORT_CONFIRMED: '批次已写入，请在相应业务中维护数据。',
  COURSE_ARCHIVED: '课程已结课，历史材料可以查看。', TASK_LOCKED: '任务当前状态不允许此操作。',
  PARTICIPATION_CLOSED: '当前参与状态不允许提交。', INVALID_PARTICIPANTS: '请检查适用学生与当前名册。',
  INVALID_DEFINITION: '请检查实验定义或模板。要求引用实验读数时，至少添加一个读数栏。',
  TASK_RECIPIENTS_REQUIRED: '请在实验草稿中选择至少一位在课学生，保存后再发布。',
  ASSIGNMENT_DEADLINE_PASSED: '报告常规截止时间已过，请为补派学生设置未来的个人截止时间。',
  INVALID_DEADLINE: '请核对提交期限和课次时间。', INVALID_SCORE: '分项分数超出评分范围。',
  MISSING_SCORE: '公布前请填齐分项得分。', REASON_REQUIRED: '请填写本次变更原因。',
  ATTENDANCE_ROSTER_LOCKED: '本课次已有考勤记录。请保留已记录考勤的学生，可为其他学生另排课次。',
  ATTENDANCE_REVIEW_REQUIRED: '请选择本次更正后的正式考勤状态。',
  CHECKIN_INVALID: '请核对签到码和开放时段。', MAKEUP_REQUIRED: '请选择属于原实验的补做课次。',
  LEGACY_MAKEUP_REVIEW_REQUIRED: '请核对旧申请的原补做名单和个人截止时间。',
  QUIZ_IMPORT_ROWS: '请修正表格中的问题后重新导入。',
  QUIZ_NOT_OPEN: '小测当前未开放。', QUIZ_INCOMPLETE: '请先完成所有题目。',
  QUIZ_ALREADY_SUBMITTED: '答卷已经正式提交。', QUIZ_PUBLISHED: '小测已经发布。',
  JOURNAL_CONFLICT: '其他终端已更新原始记录，请核对两个版本。',
  REPORT_CONFLICT: '其他终端已更新报告草稿，请核对两个版本。',
  REPORT_PREVIEW_STALE: '草稿或原始记录已更新，请重新预览。',
  REPORT_INCOMPLETE: '报告仍缺少必填内容。', REPORT_LOCKED: '报告当前状态不允许此操作。',
  REPORT_VERSION_CHANGED: '已有更新的正式版本，请重载批阅队列。',
  DEADLINE_PASSED: '已超过本次提交期限。', INVALID_MATERIALS: '请核对所引用的材料。',
  IMPORT_HEADERS: '表头与所选模板不一致。', IMPORT_STALE: '预检依据已变化，请重新选择文件预检。',
  IMPORT_INVALID: '请修正所有错误后重新预检。', IMPORT_LIMIT: '文件超过当前导入行数上限。',
  SPREADSHEET_TOO_LARGE: '工作簿解压后超出允许的体积，请按实际使用区域另存或拆分后重试。',
  INVALID_SPREADSHEET: '请上传可读取的 UTF-8 CSV 或 XLSX。', FILE_EMPTY: '文件为空。',
  FILE_TOO_LARGE: '文件超过当前上传上限。', FILE_TYPE: '文件格式不符合当前入口要求。',
  PDF_INVALID: 'PDF 无法读取或没有页面，请重新导出并上传。',
  PDF_ENCRYPTED: '此 PDF 受密码保护，请导出无需密码的 PDF 后重新上传。',
  NOT_FOUND: '找不到相关记录。', REQUEST_FAILED: '操作暂未完成，请重试。',
}
export function explain(error) {
  const prefix = errors[error?.code] ?? errors.REQUEST_FAILED
  const details = error?.detail?.missing ?? error?.detail?.expected
  const limit = error?.detail?.limit
  if (Number.isFinite(limit)) {
    if (error.code === 'FILE_TOO_LARGE') return '单个文件上限为 ' + fileSize(limit) + '，请压缩或拆分后重试。'
    if (error.code === 'IMPORT_LIMIT') return '每批最多导入 ' + limit + ' 行，请拆分后重试。'
  }
  const column = error?.code === 'IMPORT_HEADERS' && error?.detail?.column
  const location = column ? '请检查第 1 行第 ' + column + ' 列。' : ''
  return [prefix, location, details?.join('、')].filter(Boolean).join(' ')
}
