import { Bell, BookOpen, CalendarDays, ClipboardCheck, ClipboardPenLine, FilePenLine, Files, ListChecks, MapPin } from 'lucide-vue-next'

export const itemTypes = {
  checkin: { label: '签到开放', action: '去签到', icon: MapPin, tone: 'teal' },
  quiz: { label: '课前小测', action: '去作答', icon: ListChecks, tone: 'blue' },
  report: { label: '待交报告', action: '写报告', icon: FilePenLine, tone: 'indigo' },
  revision: { label: '待修订', action: '去修订', icon: ClipboardPenLine, tone: 'amber' },
  review: { label: '待批阅', action: '去批阅', countLabel: '份待批', icon: ClipboardCheck, tone: 'blue' },
  'overdue-return': { label: '重交逾期', action: '查看逾期报告', countLabel: '份逾期', icon: ClipboardPenLine, tone: 'amber' },
  requests: { label: '待处理申请', action: '处理申请', icon: Files, tone: 'amber' },
  draft: { label: '实验草稿', action: '编辑草稿', icon: FilePenLine, tone: 'indigo' },
  meeting: { label: '实验课次', action: '查看课次', icon: CalendarDays, tone: 'teal' },
}

export const summaries = {
  student: [
    { label: '可签到', kinds: ['checkin'], icon: MapPin, tone: 'teal' },
    { label: '待作答', kinds: ['quiz'], icon: ListChecks, tone: 'blue' },
    { label: '待交与修订', kinds: ['report', 'revision'], icon: FilePenLine, tone: 'indigo' },
    { label: '未读消息', target: 'notices', icon: Bell, tone: 'amber' },
  ],
  teacher: [
    { label: '待批报告', kinds: ['review'], icon: ClipboardCheck, tone: 'blue' },
    { label: '待处理申请', kinds: ['requests'], icon: Files, tone: 'amber' },
    { label: '实验草稿', kinds: ['draft'], icon: FilePenLine, tone: 'indigo' },
    { label: '在授课程', target: 'courses', icon: BookOpen, tone: 'teal' },
  ],
}

const fullDate = new Intl.DateTimeFormat('zh-CN', { month: 'long', day: 'numeric', weekday: 'long' })
const shortDate = new Intl.DateTimeFormat('zh-CN', { month: 'short', day: 'numeric' })
const clock = new Intl.DateTimeFormat('zh-CN', { hour: '2-digit', minute: '2-digit', hour12: false })
const dayKey = (value) => new Date(value).toDateString()

export const todayLabel = () => fullDate.format(new Date())
export const meetingDate = (value) => shortDate.format(new Date(value))
export const meetingTime = (value) => clock.format(new Date(value))
export const isToday = (value) => dayKey(value) === dayKey(new Date())
export const deadlineLabel = (value) => (isToday(value) ? '今天' : meetingDate(value)) + ' ' + meetingTime(value)
