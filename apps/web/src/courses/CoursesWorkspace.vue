<script setup>
import PagedList from '../workspace/PagedList.vue'
import ConfirmAction from '../workspace/ConfirmAction.vue'
import FeedbackMessage from '../workspace/FeedbackMessage.vue'
import { useNotice } from '../workspace/useNotice.js'
import { computed, nextTick, ref, watch } from 'vue'
import { Archive, ArrowRight, BookOpen, CirclePlus, Search } from 'lucide-vue-next'
import SectionTabs from '../workspace/SectionTabs.vue'
import { at, lab, operationKey } from '../labs/labApi.js'
import { courses } from '../api/courses.js'

const props = defineProps({ role: { type: String, required: true }, active: Boolean })
const emit = defineEmits(['session-expired', 'open'])
const modeLabels = { open: '开放选课', code: '课程码加入', closed: '暂不开放' }
const messages = {
  COURSE_FORBIDDEN: '当前角色无法执行此操作。',
  COURSE_NOT_FOUND: '没有找到该课程，请核对课程码。',
  COURSE_HAS_HISTORY: '该课程已有成员、实验或教学记录，可在课程设置中结课。',
  COURSE_ARCHIVED: '课程已结课，可以在历史课程查看。',
  COURSE_JOIN_UNAVAILABLE: '该课程当前无法通过此方式加入。',
  PASSWORD_CHANGE_REQUIRED: '请先更新初始密码。',
  INVALID_INPUT: '请检查填写内容，再重试。',
  NETWORK_UNAVAILABLE: '暂时无法连接，请重试。',
}

const work = ref(null)
const section = ref('active')
const courseQuery = ref('')
const sectionItems = computed(() => [
  { id: 'active', label: '当前课程', icon: BookOpen }, { id: 'history', label: '历史课程', icon: Archive },
  ...(props.role === 'student' ? [{ id: 'enrol', label: '加入课程', icon: CirclePlus }] : []),
])
const query = computed(() => courseQuery.value.trim().toLocaleLowerCase())
const visible = computed(() => work.value?.mine.filter((item) =>
  Boolean(item.archived || item.historical) === (section.value === 'history') &&
  [item.name, item.term, item.teacher_name].some((text) => text.toLocaleLowerCase().includes(query.value))) ?? [])
const search = ref('')
const activeSearch = ref('')
const code = ref('')
const editor = ref(null)
const selection = ref(null)
const confirmation = ref(null)
const error = ref('')
const { notice, showNotice, clearNotice } = useNotice()
const busy = ref(false)

function startCourse() {
  editor.value = { name: '', term: '', description: '', join_mode: 'open', request_key: operationKey() }
  error.value = ''
  clearNotice()
}

async function run(action) {
  if (busy.value) return
  error.value = ''
  clearNotice()
  busy.value = true
  try {
    await action()
  } catch (failure) {
    if (failure.code === 'SESSION_EXPIRED') emit('session-expired')
    else error.value = messages[failure.code] ?? '暂时无法完成，请重试。'
  } finally {
    busy.value = false
  }
}

async function refresh(q = activeSearch.value) {
  work.value = await courses.list(props.role, q)
  activeSearch.value = q
}

function save() {
  return run(async () => {
    const result = await courses.create(editor.value)
    editor.value = null
    showNotice('已创建「' + result.name + '」。')
    await refresh()
  })
}

function previewJoin(id = null) {
  const enteredCode = code.value.trim()
  return run(async () => {
    const preview = id ? await courses.preview(id) : await courses.previewCode(enteredCode)
    selection.value = { id, enteredCode, preview, changed: false }
    await nextTick()
    confirmation.value?.showModal()
  })
}

function confirmJoin() {
  const { id, enteredCode, preview } = selection.value
  return run(async () => {
    let result
    try {
      result = id ? await courses.join(id, preview.conflict_key) : await courses.joinCode(enteredCode, preview.conflict_key)
    } catch (failure) {
      if (failure.code !== 'COURSE_SCHEDULE_CHANGED') throw failure
      const refreshed = id ? await courses.preview(id) : await courses.previewCode(enteredCode)
      selection.value = { id, enteredCode, preview: refreshed, changed: true }
      return
    }
    confirmation.value?.close()
    if (!id) code.value = ''
    showNotice('已加入「' + result.name + '」。')
    courseQuery.value = ''
    section.value = 'active'
    await refresh()
  })
}

function removeCourse(course) {
  return run(async () => {
    try {
      await lab('/courses/' + course.id, 'DELETE')
    } catch (failure) {
      if (['COURSE_HAS_HISTORY', 'COURSE_NOT_FOUND', 'COURSE_ARCHIVED'].includes(failure.code)) {
        await refresh().catch(() => {})
      }
      throw failure
    }
    work.value.mine = work.value.mine.filter(item => item.id !== course.id)
    showNotice('已删除「' + course.name + '」。')
  })
}

watch(() => props.active, (active) => { if (active) run(refresh) }, { immediate: true })
</script>

<template>
  <section class="courses" aria-labelledby="courses-title">
    <header class="section-head">
      <h1 id="courses-title">{{ role === 'teacher' ? '教学课程' : '我的课程' }}</h1>
      <button v-if="role === 'teacher' && !editor" class="primary inline" type="button" :disabled="busy" @click="startCourse">创建课程</button>
    </header>
    <form v-if="editor" class="course-form" @submit.prevent="save">
      <h2>创建课程</h2>
      <label>课程名称<input v-model="editor.name" :disabled="busy" required></label>
      <label>学期<input v-model="editor.term" :disabled="busy" required></label>
      <label>学生加入方式
        <select v-model="editor.join_mode" :disabled="busy">
          <option v-for="(label, mode) in modeLabels" :key="mode" :value="mode">{{ label }}</option>
        </select>
      </label>
      <label>课程说明<textarea v-model="editor.description" :disabled="busy" rows="2"></textarea></label>
      <div class="controls">
        <button class="primary inline" type="submit" :disabled="busy">保存课程</button>
        <button class="secondary" type="button" :disabled="busy" @click="editor = null">取消</button>
      </div>
    </form>

    <FeedbackMessage :message="notice" @dismiss="clearNotice" />
    <FeedbackMessage :message="error" kind="error" @dismiss="error = ''" />
    <button v-if="error && !work && !editor" class="secondary reload" type="button" :disabled="busy" @click="run(refresh)">重新加载</button>
    <p v-if="busy" class="course-note" role="status">正在处理…</p>
    <SectionTabs v-if="work" :items="sectionItems" :active="section" label="课程分区" @select="section = $event" />
    <label v-if="work && section !== 'enrol' && work.mine.length" class="course-search">
      <Search :size="17" aria-hidden="true" /><span class="sr-only">搜索我的课程</span>
      <input v-model="courseQuery" type="search" placeholder="搜索课程、学期或教师">
    </label>
    <p v-if="work && !visible.length && section !== 'enrol'" class="course-note">
      {{ query ? '没有匹配的课程。' : section === 'history' ? '暂无历史课程。' :
        role === 'teacher' ? '创建课程后，可安排实验和维护名册。' : '请前往「加入课程」选择课程或输入课程码。' }}
    </p>
    <PagedList :items="visible" label="我的课程分页" v-if="section !== 'enrol' && visible.length" :reset-key="section + ':' + courseQuery" v-slot="{ rows }">
      <div class="course-grid">
        <article v-for="course in rows" :key="course.id">
          <div class="course-meta course-heading">
            <BookOpen :size="17" aria-hidden="true" /><span>{{ course.term }} · {{ course.teacher_name }}</span>
          </div>
          <h2>{{ course.name }}</h2>
          <p v-if="course.description">{{ course.description }}</p>
          <p v-if="role === 'teacher'" class="course-meta">{{ modeLabels[course.join_mode] }} · {{ course.member_count }} 位学生</p>
          <p v-if="course.join_code" class="course-code">课程码 <code>{{ course.join_code }}</code></p>
          <div class="controls course-card__actions">
            <button class="secondary" type="button" @click="emit('open', { id: course.id, courses: work.mine })">
              打开实验工作区 <ArrowRight :size="16" aria-hidden="true" />
            </button>
            <ConfirmAction v-if="role === 'teacher' && course.can_delete" label="删除课程"
              :message="'删除「' + course.name + '」及其课程码？'" :busy="busy" @confirm="removeCourse(course)" />
          </div>
        </article>
      </div>
    </PagedList>

    <div v-if="role === 'student' && section === 'enrol'" class="enrol-section">
      <form class="quick-form" @submit.prevent="previewJoin()">
        <label>课程码<input v-model="code" :disabled="busy" required autocomplete="off"></label>
        <button class="secondary" type="submit" :disabled="busy">加入课程</button>
      </form>
      <h2>开放选课</h2>
      <form class="quick-form" @submit.prevent="run(() => refresh(search.trim()))">
        <label>按课程名、学期或教师搜索<input v-model="search" :disabled="busy" type="search"></label>
        <button class="secondary" type="submit" :disabled="busy">搜索</button>
      </form>
      <p v-if="work && !work.available.length" class="course-note">没有符合条件的开放课程。</p>
      <PagedList :items="work.available" label="开放选课分页" v-if="work?.available.length" :reset-key="activeSearch" v-slot="{ rows }">
        <div class="course-grid">
          <article v-for="course in rows" :key="course.id">
            <div class="course-meta course-heading">
              <BookOpen :size="17" aria-hidden="true" /><span>{{ course.term }} · {{ course.teacher_name }}</span>
            </div>
            <h2>{{ course.name }}</h2>
            <p v-if="course.description">{{ course.description }}</p>
            <button class="secondary" type="button" :disabled="busy" @click="previewJoin(course.id)">选课</button>
          </article>
        </div>
      </PagedList>
    </div>
    <dialog ref="confirmation" class="workspace-dialog course-dialog" aria-labelledby="join-title"
      @close="selection = null" @cancel="busy && $event.preventDefault()">
      <div v-if="selection" class="workspace-dialog__body">
        <h2 id="join-title">确认选课</h2>
        <div>
          <h3>{{ selection.preview.course.name }}</h3>
          <p>{{ selection.preview.course.term }} · {{ selection.preview.course.teacher_name }}</p>
        </div>
        <p v-if="selection.changed" role="status">课次安排已更新，请重新确认。</p>
        <div v-if="selection.preview.conflict_count" class="course-dialog__warning" role="status">
          <strong>检测到 {{ selection.preview.conflict_count }} 处课次重叠</strong>
          <ul>
            <li v-for="(conflict, index) in selection.preview.conflicts" :key="index">
              本课 {{ at(conflict.course_starts_at) }} 与「{{ conflict.course_name }}」{{ at(conflict.enrolled_starts_at) }} 重叠
            </li>
          </ul>
          <p>提示依据已发布的开课时间与签到截止。</p>
        </div>
        <p v-else>{{ selection.preview.scheduled_count ? '已发布课次暂未发现时间重叠。' : '暂无可核对的已发布课次。' }}</p>
        <p v-if="error" role="alert" class="error">{{ error }}</p>
        <div class="controls workspace-dialog__actions">
          <button class="secondary" type="button" autofocus :disabled="busy" @click="confirmation.close()">取消</button>
          <button class="primary lab-inline" type="button" :disabled="busy" @click="confirmJoin">
            {{ selection.preview.conflict_count ? '仍然加入' : '确认加入' }}
          </button>
        </div>
      </div>
    </dialog>
  </section>
</template>

<style scoped>
.courses, .enrol-section { display: grid; gap: 15px; }
.section-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; }
.inline { width: auto; margin: 0; }
.course-note,.course-meta { color: var(--muted); font-size: 14px; }
.course-meta { font-size: 13px; }
.course-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(285px, 100%), 1fr)); gap: 14px; }
article,.course-form { background: var(--paper); border: 1px solid var(--line); border-radius: var(--workspace-radius); padding: 19px; overflow-wrap: anywhere; box-shadow: var(--workspace-shadow); }
article { display: flex; flex-direction: column; gap: 9px; align-items: start; }
article h2 { font-size: 19px; }
article p { font-size: 14px; }
.course-heading { display: flex; gap: 8px; align-items: center; }
.course-heading svg { flex-shrink: 0; color: var(--accent); }
.course-card__actions, article > button { margin-top: auto; }
.course-card__actions { padding-top: 8px; }
article .secondary { display: inline-flex; align-items: center; gap: 9px; font-size: 14px; }
article:focus-within { border-color: var(--accent); }
.reload { justify-self: start; }
.course-card__actions { align-items: flex-start; }
.course-code code { background: var(--sky); border-radius: 4px; padding: 3px 5px; }
.course-form { display: grid; gap: 12px; }
.courses label { margin: 0; }
label input,label select,label textarea { display: block; width: 100%; margin-top: 4px; }
select { font: inherit; color: inherit; border: 1px solid var(--line); border-radius: var(--control-radius); padding: 8px; background: var(--paper); }
.course-dialog h3 { font-size: 17px; margin: 0; }
.course-dialog p { color: var(--muted); }
.course-dialog__warning { border-radius: 10px; background: #fff5e5; color: #704615; padding: 12px; font-size: 14px; }
.course-dialog__warning ul { margin-block: 6px; padding-inline-start: 18px; }
.course-dialog__warning p { color: inherit; }
.quick-form { display: flex; gap: 10px; align-items: end; }
.quick-form label { flex: 1; }
.enrol-section { background: var(--paper); border: 1px solid var(--line); border-radius: 16px; padding: clamp(14px, 2.6vw, 25px); }
.course-search { position: relative; max-width: 340px; color: var(--muted); }
.course-search svg { position: absolute; left: 12px; top: 18px; }
.course-search input { padding-left: 38px; }
@media (max-width: 540px) {
  .quick-form { flex-wrap: wrap; }
  .quick-form label { flex-basis: 100%; }
}
</style>
