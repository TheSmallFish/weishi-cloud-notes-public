<script setup>
import ExportFile from '../workspace/ExportFile.vue'
import LabState from './LabState.vue'
import FeedbackMessage from '../workspace/FeedbackMessage.vue'
import PagedList from '../workspace/PagedList.vue'
import ConfirmAction from '../workspace/ConfirmAction.vue'
import { computed, onMounted, ref } from 'vue'
import ReportContent from './ReportContent.vue'
import { reportChanges } from './reportDiff.js'
import { at, iso, lab, labPath, operationKey } from './labApi.js'
import { useLabAction } from './useLabAction.js'

const props = defineProps({ id: Number, teacher: Boolean, archived: Boolean })
const emit = defineEmits(['version', 'expired'])
const { run, busy, error, status, showStatus, clearStatus } = useLabAction(() => emit('expired'))
const version = ref(null)
const comparison = ref(null)
const compared = computed(() => {
  if (!comparison.value || !version.value) return null
  const [before, after] = [comparison.value, version.value].sort((a, b) => a.number - b.number)
  return { before: before.number, after: after.number, changes: reportChanges(before.snapshot, after.snapshot) }
})
const discussion = ref([])
const message = ref('')
const pendingMessages = new Map()
const snippets = ref([])
const snippet = ref(null)
const marks = ref({})
const feedback = ref('')
const reason = ref('')
const returnNote = ref('')
const returnDue = ref('')
const pendingReviews = new Map()
const prefix = '/versions/' + props.id
const grading = computed(() => props.teacher && version.value?.current &&
  ((version.value.state === 'reviewing' && !props.archived) || version.value.state === 'graded'))

async function refresh() {
  const [current, messages] = await Promise.all([lab(prefix), lab(prefix + '/discussion')])
  version.value = current
  marks.value = { ...current.review?.marks }
  feedback.value = current.review?.feedback ?? ''
  discussion.value = messages
}
function requestKeyFor(pending, body) {
  const signature = JSON.stringify(body)
  if (!pending.has(signature)) pending.set(signature, operationKey())
  return pending.get(signature)
}
function compare(id) {
  comparison.value = null
  if (id) return run(async () => { comparison.value = await lab('/versions/' + id) })
}
function start() {
  return run(async () => { await lab(prefix + '/review', 'POST'); await refresh() }, '已开始批阅。')
}
function save(publish) {
  return run(async () => {
    const cleanMarks = Object.fromEntries(Object.entries(marks.value).filter(([, value]) => value !== '' && value != null))
    const body = { marks: cleanMarks, feedback: feedback.value, publish, reason: reason.value.trim() || null }
    await lab(prefix + '/review', 'PUT', { ...body, request_key: requestKeyFor(pendingReviews, body) })
    await refresh()
    pendingReviews.clear()
    reason.value = ''
  }, publish ? '成绩已公布。' : '批阅草稿已保存。')
}
function sendBack() {
  return run(async () => {
    await lab(prefix + '/return', 'POST', { note: returnNote.value, due_at: iso(returnDue.value) })
    await refresh()
  }, '已退回学生修订。')
}
async function openNext() {
  const next = await run(async () => {
    const task = await lab('/tasks/' + version.value.task_id)
    return task.reports.find((row) => row.id !== version.value.id && ['submitted', 'reviewing'].includes(row.state)) ?? null
  })
  if (next) emit('version', next.id, 'review')
  if (next === null) showStatus('当前实验的待批报告已处理完。')
}
function postMessage() {
  return run(async () => {
    const body = { message: message.value }
    await lab(prefix + '/discussion', 'POST', { ...body, request_key: requestKeyFor(pendingMessages, body) })
    discussion.value = await lab(prefix + '/discussion')
    pendingMessages.clear()
    message.value = ''
  }, '已发送。')
}
function removeSnippet(id) {
  return run(async () => {
    await lab('/feedback/' + id, 'DELETE')
    if (snippet.value?.id === id) snippet.value = null
    snippets.value = await lab('/feedback')
  }, '已删除常用评语。')
}

function saveSnippet() {
  const row = snippet.value
  return run(async () => {
    await lab('/feedback' + (row.id ? '/' + row.id : ''), row.id ? 'PUT' : 'POST', { text: row.text })
    snippet.value = null
    snippets.value = await lab('/feedback')
  }, '常用评语已保存。')
}
onMounted(() => run(async () => {
  await refresh()
  if (props.teacher) snippets.value = await lab('/feedback')
}))
</script>
<template>
  <section class="lab-space">
    <h2>正式报告<template v-if="version"> · 版本 {{ version.number }}</template></h2>
    <FeedbackMessage :message="error" kind="error" @dismiss="error = ''" /><FeedbackMessage :message="status" @dismiss="clearStatus" />
    <template v-if="version">
      <p class="lab-meta">回执 #{{ version.id }} · {{ at(version.submitted_at) }}
        <span v-if="version.current" class="lab-state">当前有效版本</span>
        <LabState v-if="version.current" :state="version.state" />
      </p>
      <div class="controls">
        <ExportFile v-if="version.snapshot.mode !== 'pdf'" :href="labPath + prefix + '/report.pdf'"
          :filename="'实验报告-' + version.id + '.pdf'" label="保存本版本 PDF" @expired="emit('expired')" />
        <ExportFile v-if="version.snapshot.record" :href="labPath + prefix + '/readings.csv'"
          :filename="'实验读数-' + version.id + '.csv'" label="保存本版本读数 CSV" @expired="emit('expired')" />
        <button v-if="teacher && !archived && version.current && ['graded', 'returned'].includes(version.state)"
          type="button" class="secondary" :disabled="busy" @click="openNext">下一份待批报告</button>
      </div>
      <div v-if="version.history.length > 1" class="form-line">
        <label>查看正式版本<select :value="version.id" :disabled="busy" @change="emit('version', Number($event.target.value))">
          <option v-for="item in version.history" :key="item.id" :value="item.id">版本 {{ item.number }}</option>
        </select></label>
        <label>对照另一版本<select :disabled="busy" @change="compare($event.target.value)"><option value="">选择版本</option>
          <option v-for="item in version.history.filter(row => row.id !== version.id)" :key="item.id" :value="item.id">版本 {{ item.number }}</option>
        </select></label>
      </div>
      <section v-if="compared" class="lab-inset lab-space" aria-label="版本差异">
        <h3>版本差异 · {{ compared.before }} → {{ compared.after }}</h3>
        <ul v-if="compared.changes.length" class="scroll-region" tabindex="0">
          <li v-for="(item, index) in compared.changes" :key="index">
            <span class="lab-state">{{ item.category }} · {{ item.action }}</span> {{ item.name }}
          </li>
        </ul>
        <p v-else class="lab-note">两版正文与材料一致。</p>
      </section>
      <div :class="{ 'lab-two': comparison }">
        <ReportContent :snapshot="version.snapshot" :version-id="version.id" />
        <div v-if="comparison"><p class="lab-meta">对照版本 {{ comparison.number }}</p>
          <ReportContent :snapshot="comparison.snapshot" :version-id="comparison.id" :charts="false" /></div>
      </div>
      <button v-if="teacher && !archived && version.current && version.state === 'submitted'" class="primary lab-inline"
        :disabled="busy" @click="start">确认开始批阅</button>
      <section v-if="version.review?.published_at" class="lab-inset">
        <h3>已公布评价 · {{ version.review.score }} 分</h3>
        <dl class="scroll-region" tabindex="0"><template v-for="item in version.snapshot.definition.rubric" :key="item.key">
          <dt>{{ item.label }}</dt><dd>{{ version.review.marks[item.key] }} / {{ item.max_score }}</dd></template></dl>
        <p v-if="version.review.feedback" class="lab-wrap">{{ version.review.feedback }}</p>
      </section>
      <div v-if="grading" class="lab-space">
        <form class="lab-form" @submit.prevent="save(true)">
          <h3>{{ version.state === 'graded' ? '更正公布结果' : '分项评分' }}</h3>
          <div class="form-line scroll-region" role="region" tabindex="0" aria-label="各项评分">
            <label v-for="item in version.snapshot.definition.rubric" :key="item.key">{{ item.label }}（满分 {{ item.max_score }}）
              <input v-model.number="marks[item.key]" type="number" min="0" :max="item.max_score" step="any" :disabled="busy">
            </label>
          </div>
          <label v-if="snippets.length">选用常用评语<select :disabled="busy" @change="feedback += (feedback ? '\n' : '') + $event.target.value; $event.target.value = ''">
            <option value="">选择后可继续编辑</option><option v-for="item in snippets" :key="item.id" :value="item.text">{{ item.text }}</option>
          </select></label>
          <label>评语<textarea v-model="feedback" rows="3" :disabled="busy"></textarea></label>
          <label v-if="version.state === 'graded'">更正原因<input v-model="reason" :disabled="busy" required></label>
          <div class="controls">
            <button v-if="version.state === 'reviewing'" type="button" class="secondary" :disabled="busy" @click="save(false)">保存批阅草稿</button>
            <button class="primary lab-inline" :disabled="busy">{{ version.state === 'graded' ? '公布更正' : '公布成绩' }}</button>
          </div>
        </form>
        <details class="lab-inset">
          <summary>维护常用评语</summary>
          <div class="controls"><button class="secondary" :disabled="busy" @click="snippet = { text: '' }">新增常用评语</button></div>
          <PagedList :items="snippets" label="常用评语分页" v-slot="{ rows }">
            <div v-for="item in rows" :key="item.id" class="lab-head">
              <span>{{ item.text }}</span>
              <div class="controls">
                <button type="button" class="quiet" :disabled="busy" @click="snippet = { ...item }">编辑评语</button>
                <ConfirmAction label="删除常用评语" message="从常用评语中删除此条？已写入报告的评语会保留。"
                  :busy="busy" @confirm="removeSnippet(item.id)" />
              </div>
            </div>
          </PagedList>
          <form v-if="snippet" class="lab-form" @submit.prevent="saveSnippet">
            <label>评语<textarea v-model="snippet.text" :disabled="busy" required></textarea></label><button class="secondary" :disabled="busy">保存常用评语</button>
          </form>
        </details>
        <form v-if="version.state === 'reviewing'" class="lab-form" @submit.prevent="sendBack">
          <h3>退回报告</h3><label>修改意见<textarea v-model="returnNote" :disabled="busy" required></textarea></label>
          <label>重交截止<input v-model="returnDue" type="datetime-local" :disabled="busy" required></label>
          <button class="secondary" :disabled="busy">确认退回</button>
        </form>
      </div>
      <section class="lab-space">
        <h3>版本留言</h3>
        <p v-if="!discussion.length" class="lab-note">暂无留言。</p>
        <PagedList :items="discussion" label="报告讨论分页" v-slot="{ rows }">
          <div v-for="entry in rows" :key="entry.id" class="lab-card">
            <strong>{{ entry.author }}</strong><span class="lab-meta"> · {{ at(entry.created_at) }}</span>
            <p class="lab-wrap">{{ entry.message }}</p>
          </div>
        </PagedList>
        <form class="lab-form" @submit.prevent="postMessage">
          <label>回复当前版本<textarea v-model="message" :disabled="busy" required></textarea></label>
          <button class="primary lab-inline" :disabled="busy">发送留言</button>
        </form>
      </section>
    </template>
  </section>
</template>
