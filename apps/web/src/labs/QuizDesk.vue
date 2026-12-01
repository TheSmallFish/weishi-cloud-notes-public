<script setup>
import FeedbackMessage from '../workspace/FeedbackMessage.vue'
import PagedList from '../workspace/PagedList.vue'
import ConfirmAction from '../workspace/ConfirmAction.vue'
import { onMounted, ref, watch } from 'vue'
import QuizImport from './QuizImport.vue'
import QuizQuestionFields from './QuizQuestionFields.vue'
import { at, iso, lab } from './labApi.js'
import { useLabAction } from './useLabAction.js'

const props = defineProps({ task: Object, tasks: Array, login: String })
const emit = defineEmits(['refresh', 'expired'])
const { run, busy, error, status, showStatus, clearStatus } = useLabAction(() => emit('expired'))
const question = () => ({ prompt: '', options: ['', ''], correct: 0, points: 1, explanation: '' })
const setup = ref({ questions: [question()], opens_at: '', closes_at: '', reveal: 'after_close' })
const bank = ref([])
const bankEdit = ref(null)
const copy = (value) => JSON.parse(JSON.stringify(value))
const configuring = () => props.task.teacher && !props.task.quiz && !props.task.archived && props.task.status === 'published'

function editBank(item) {
  bankEdit.value = item ? { id: item.id, question: copy(item.question) } : { question: question() }
}

function appendQuestions(items, maxQuestions = Infinity) {
  const list = setup.value.questions
  const blank = list.length === 1 && JSON.stringify(list[0]) === JSON.stringify(question())
  const retained = blank ? [] : list
  if (retained.length + items.length > maxQuestions) {
    error.value = '合并后超过本次小测的 ' + maxQuestions + ' 题上限。请移除部分题目后重试。'
    return false
  }
  setup.value.questions = [...retained, ...copy(items)]
  return true
}
function importDraft(batch) {
  clearStatus()
  error.value = ''
  if (appendQuestions(batch.questions, batch.max_questions)) {
    showStatus('已加入 ' + batch.questions.length + ' 道题，可编辑后发布。')
  }
}
function importBank(batch) {
  error.value = ''
  bank.value = [...batch.questions, ...bank.value]
  showStatus(batch.questions.length ? '已导入 ' + batch.questions.length + ' 道题到题库。' : '文件中的题目已在题库中。')
}

function removeBankQuestion(id) {
  return run(async () => {
    await lab('/quiz-bank/' + id, 'DELETE')
    if (bankEdit.value?.id === id) bankEdit.value = null
    bank.value = await lab('/quiz-bank')
  }, '已删除题库题目。')
}

function saveBankQuestion() {
  const row = bankEdit.value
  return run(async () => {
    const saved = await lab('/quiz-bank' + (row.id ? '/' + row.id : ''), row.id ? 'PUT' : 'POST', row.question)
    const index = bank.value.findIndex((item) => item.id === saved.id)
    if (index === -1) bank.value.unshift(saved)
    else bank.value.splice(index, 1, saved)
    bankEdit.value = null
  }, '题目已保存到题库。')
}

onMounted(() => {
  if (props.task.teacher) run(async () => { bank.value = await lab('/quiz-bank') })
})

const cacheKey = 'weishi/quiz/' + props.login + '/' + props.task.id
const answers = ref({ ...props.task.quiz?.answers })
try {
  if (!props.task.quiz?.submitted_at) Object.assign(answers.value, JSON.parse(localStorage.getItem(cacheKey) || '{}'))
} catch {}
watch(answers, (value) => {
  try { localStorage.setItem(cacheKey, JSON.stringify(value)) } catch {}
}, { deep: true })

function reuse(value) {
  if (!value) return
  return run(async () => {
    const source = (await lab('/tasks/' + value)).quiz
    if (source) setup.value.questions = copy(source.questions)
  })
}
function publish() {
  const data = setup.value
  return run(async () => {
    await lab('/tasks/' + props.task.id + '/quiz', 'POST', { ...data, opens_at: iso(data.opens_at), closes_at: iso(data.closes_at) })
    emit('refresh')
  }, '小测已发布。')
}
function save(submit) {
  return run(async () => {
    await lab('/tasks/' + props.task.id + '/quiz/' + (submit ? 'submit' : 'answers'), submit ? 'POST' : 'PUT', { answers: answers.value })
    try { localStorage.removeItem(cacheKey) } catch {}
    emit('refresh')
  }, submit ? '已正式提交答卷。' : '答卷草稿已保存。')
}
</script>

<template>
  <section class="lab-space">
    <h2>课前小测</h2>
    <FeedbackMessage :message="error" kind="error" @dismiss="error = ''" /><FeedbackMessage :message="status" @dismiss="clearStatus" />
    <details v-if="task.teacher" class="lab-card">
      <summary>我的单选题库</summary>
      <div class="lab-space">
        <button class="secondary lab-inline" type="button" :disabled="busy" @click="editBank()">新建题库题目</button>
        <QuizImport v-if="!task.archived" target="bank" @imported="importBank" @expired="emit('expired')" />
        <p v-if="!bank.length" class="lab-note">题库中暂无单选题。</p>
        <PagedList :items="bank" label="题库分页" v-slot="{ rows }">
          <div v-for="item in rows" :key="item.id" class="lab-head">
            <span>{{ item.question.prompt }}</span>
            <div class="controls">
              <button v-if="configuring()" class="secondary" type="button" :disabled="busy" @click="appendQuestions([item.question])">加入本次小测</button>
              <button class="quiet" type="button" :disabled="busy" @click="editBank(item)">编辑题库题目</button>
              <ConfirmAction label="删除题目" message="从题库删除此题？已发布的小测会保留原题。"
                :busy="busy" @confirm="removeBankQuestion(item.id)" />
            </div>
          </div>
        </PagedList>
        <form v-if="bankEdit" class="lab-form" @submit.prevent="saveBankQuestion">
          <QuizQuestionFields :question="bankEdit.question" group="bank" />
          <div class="controls">
            <button class="primary lab-inline" :disabled="busy">保存题库题目</button>
            <button class="quiet" type="button" :disabled="busy" @click="bankEdit = null">取消</button>
          </div>
        </form>
      </div>
    </details>
    <form v-if="configuring()" class="lab-form" @submit.prevent="publish">
      <QuizImport target="draft" @imported="importDraft" @expired="emit('expired')" />
      <label>从已发布小测复用题目
        <select @change="reuse($event.target.value)"><option value="">请选择本课程其他实验</option>
          <option v-for="item in tasks.filter(row => row.id !== task.id && row.status === 'published')" :key="item.id" :value="item.id">{{ item.title }}</option></select>
      </label>
      <div class="form-line">
        <label>开放时间<input v-model="setup.opens_at" type="datetime-local" required></label>
        <label>截止时间<input v-model="setup.closes_at" type="datetime-local" required></label>
        <label>公布解析<select v-model="setup.reveal"><option value="after_close">截止后</option><option value="after_submit">提交后</option></select></label>
      </div>
      <div class="scroll-region scroll-list" tabindex="0" aria-label="本次小测题目设置">
        <fieldset v-for="(item, index) in setup.questions" :key="index">
          <legend>单选题 {{ index + 1 }}</legend>
          <QuizQuestionFields :question="item" :group="'correct-' + index" />
        </fieldset>
      </div>
      <div class="controls">
        <button class="secondary" type="button" @click="setup.questions.push(question())">添加单选题</button>
        <button v-if="setup.questions.length > 1" class="quiet" type="button" @click="setup.questions.pop()">移除末题</button>
        <button class="primary lab-inline" :disabled="busy">发布小测</button>
      </div>
    </form>
    <template v-else-if="task.quiz">
      <p class="lab-meta">{{ at(task.quiz.opens_at) }} 至 {{ at(task.quiz.closes_at) }}</p>
      <p v-if="task.quiz.submitted_at" class="lab-status">已提交 {{ at(task.quiz.submitted_at) }}<template v-if="task.quiz.score != null"> · {{ task.quiz.score }} / {{ task.quiz.max_score }}</template></p>
      <p v-else-if="!task.quiz.open && !task.teacher" class="lab-note">当前时段不可作答，答卷未提交。</p>
      <div class="scroll-region scroll-list" tabindex="0" aria-label="本次小测答题区">
        <fieldset v-for="(item, index) in task.quiz.questions" :key="index" class="lab-form">
          <legend>{{ index + 1 }}. {{ item.prompt }}（{{ item.points }} 分）</legend>
          <label v-for="(option, choice) in item.options" :key="choice" class="lab-check">
            <input v-model="answers[index]" type="radio" :name="'quiz-' + index" :value="choice"
              :disabled="task.teacher || Boolean(task.quiz.submitted_at) || !task.quiz.open || task.archived">{{ option }}
          </label>
          <p v-if="item.correct !== undefined" class="lab-meta">正确答案 {{ item.options[item.correct] }} · {{ item.explanation }}</p>
        </fieldset>
      </div>
      <div v-if="!task.teacher && !task.quiz.submitted_at && task.quiz.open && !task.archived && task.active" class="controls">
        <button class="secondary" :disabled="busy" @click="save(false)">保存答卷草稿</button>
        <button class="primary lab-inline" :disabled="busy" @click="save(true)">正式提交答卷</button>
      </div>
    </template>
    <p v-else class="lab-note">本实验暂无小测。</p>
  </section>
</template>
