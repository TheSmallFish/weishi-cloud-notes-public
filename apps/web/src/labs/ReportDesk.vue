<script setup>
import FeedbackMessage from '../workspace/FeedbackMessage.vue'
import { computed, nextTick, ref, watch } from 'vue'
import ReportContent from './ReportContent.vue'
import ConfirmAction from '../workspace/ConfirmAction.vue'
import { at, lab, labPath, operationKey, stateLabels, upload } from './labApi.js'
import { useLabAction } from './useLabAction.js'

const props = defineProps({ task: Object, login: String })
const emit = defineEmits(['version', 'refresh', 'expired'])
const { run, busy, error, status, clearStatus } = useLabAction(() => emit('expired'))
const key = 'weishi/report/' + props.login + '/' + props.task.id
const clone = (value) => JSON.parse(JSON.stringify(value))
const draft = ref(clone(props.task.report))
const files = ref(props.task.report_files ?? [])
const prefix = '/tasks/' + props.task.id
const pdfName = id => files.value.find(file => file.id === id)?.name ?? '未选择 PDF'
const conflict = ref(null)
const preview = ref(null)
const previewHeading = ref(null)
const submitKey = ref('')
const writable = computed(() => props.task.active && !props.task.archived && !props.task.exempt &&
  props.task.status === 'published' && ['draft', 'submitted', 'returned'].includes(props.task.report.state))
let changed = false
try {
  const cached = localStorage.getItem(key)
  if (cached && writable.value) { draft.value = { mode: 'form', pdf_id: null, ...JSON.parse(cached) }; changed = true }
} catch {}
function keepLocal() {
  try { localStorage.setItem(key, JSON.stringify(draft.value)) } catch {}
}
function clearLocal() {
  try { localStorage.removeItem(key) } catch {}
}
watch(draft, () => {
  changed = true
  preview.value = null
  submitKey.value = ''
  keepLocal()
}, { deep: true, flush: 'sync' })

async function save() {
  try {
    const saved = await lab('/tasks/' + props.task.id + '/report', 'PUT', draft.value)
    draft.value = saved
    conflict.value = null
    changed = false
    clearLocal()
  } catch (failure) {
    if (failure.code === 'REPORT_CONFLICT') conflict.value = failure.detail.server
    throw failure
  }
}
function reconcile(keep) {
  if (keep) draft.value.revision = conflict.value.revision
  else { draft.value = conflict.value; changed = false; clearLocal() }
  conflict.value = null
  error.value = ''
}
function removeDraft() {
  return run(async () => {
    try {
      draft.value = await lab('/tasks/' + props.task.id + '/report?revision=' + draft.value.revision, 'DELETE')
      conflict.value = null
      changed = false
      clearLocal()
      emit('refresh')
    } catch (failure) {
      if (failure.code === 'REPORT_CONFLICT') conflict.value = failure.detail.server
      throw failure
    }
  }, '报告草稿已清空。')
}

function uploadPdf(event) {
  const file = event.target.files[0]
  event.target.value = ''
  if (!file) return
  return run(async () => {
    const saved = await upload(prefix + '/materials', file, { kind: 'report' })
    files.value = [...files.value, saved]
    draft.value.pdf_id = saved.id
  }, 'PDF 已上传。预览后可正式提交。')
}
function deletePdf(id) {
  return run(async () => {
    await lab('/materials/' + id, 'DELETE')
    if (draft.value.pdf_id === id) draft.value.pdf_id = null
    files.value = files.value.filter(file => file.id !== id)
  }, 'PDF 已删除。')
}

function showPreview() {
  return run(async () => {
    if (changed || draft.value.revision === 0) await save()
    preview.value = await lab('/tasks/' + props.task.id + '/report/preview')
    submitKey.value = operationKey()
    await nextTick()
    const heading = previewHeading.value
    if (heading) {
      heading.focus({ preventScroll: true })
      const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
      heading.scrollIntoView({ block: 'start', behavior: reducedMotion ? 'auto' : 'smooth' })
    }
  })
}
function submit() {
  return run(async () => {
    const response = await lab('/tasks/' + props.task.id + '/report/submit', 'POST', {
      draft_revision: preview.value.draft_revision, journal_revision: preview.value.journal_revision, request_key: submitKey.value,
    })
    preview.value = null
    emit('refresh')
    emit('version', response.id)
  }, '已正式提交。')
}
</script>
<template>
  <section class="lab-space">
    <div class="lab-head"><h2>实验报告</h2><span class="lab-state">{{ stateLabels[task.report.state] }}</span></div>
    <FeedbackMessage :message="error" kind="error" @dismiss="error = ''" /><FeedbackMessage :message="status" @dismiss="clearStatus" />
    <p v-if="task.report.return_note" class="lab-status">修订意见 {{ task.report.return_note }} · 重交截止 {{ at(task.report.return_due) }}</p>
    <section v-if="conflict" class="lab-inset">
      <h3>对照两个草稿</h3>
      <div class="lab-two">
        <div v-for="entry in [{ label: '本机', data: draft }, { label: '服务端', data: conflict }]" :key="entry.label">
          <strong>{{ entry.label }}</strong>
          <p v-if="entry.data.mode === 'pdf'">PDF 正文 · {{ pdfName(entry.data.pdf_id) }}</p>
          <p v-for="item in entry.data.mode === 'pdf' ? [] : task.definition.sections" :key="item.key">{{ item.label }} · {{ entry.data.sections[item.key] }}</p>
        </div>
      </div>
      <div class="controls"><button class="secondary" :disabled="busy" @click="reconcile(false)">载入服务端草稿</button>
        <button class="primary lab-inline" :disabled="busy" @click="reconcile(true)">继续编辑本机草稿</button></div>
    </section>
    <h3>正式版本与回执</h3>
    <p v-if="!task.versions.length" class="lab-note">暂无正式版本。</p>
    <div class="scroll-region lab-chips" tabindex="0" aria-label="报告版本">
      <button v-for="item in task.versions" :key="item.id" class="secondary" :disabled="busy" @click="emit('version', item.id)">
        版本 {{ item.number }} · {{ at(item.submitted_at) }}
      </button>
    </div>
    <form v-if="writable" class="lab-form" @submit.prevent="run(save, '报告草稿已保存。')">
      <fieldset>
        <legend>报告正文形式</legend>
        <div class="lab-chips">
          <label class="lab-check"><input v-model="draft.mode" type="radio" value="form" :disabled="busy">按栏目填写</label>
          <label class="lab-check"><input v-model="draft.mode" type="radio" value="pdf" :disabled="busy">上传自写 PDF</label>
        </div>
      </fieldset>
      <section v-if="draft.mode === 'pdf'" class="lab-inset lab-space" aria-label="PDF 正文">
        <label class="lab-upload">选择 PDF 文件<input type="file" accept=".pdf,application/pdf" :disabled="busy" @change="uploadPdf"></label>
        <label v-if="files.length">本次提交的 PDF
          <select v-model="draft.pdf_id" :disabled="busy">
            <option :value="null">请选择上传的 PDF</option>
            <option v-for="file in files" :key="file.id" :value="file.id">{{ file.name }}</option>
          </select>
        </label>
        <div v-if="draft.pdf_id" class="controls">
          <a class="lab-link" :href="labPath + '/materials/' + draft.pdf_id">保存选中的 PDF</a>
          <ConfirmAction label="删除选中的 PDF" message="删除这份已上传的 PDF？正式版本和已保存草稿引用的文件会保留。"
            :busy="busy" @confirm="deletePdf(draft.pdf_id)" />
        </div>
        <p v-if="task.definition.require_record" class="lab-note">此实验还需引用至少一条现场读数。</p>
      </section>
      <div v-else class="scroll-region scroll-list" tabindex="0" aria-label="报告正文各节">
        <label v-for="item in task.definition.sections" :key="item.key">
          {{ item.label }} <small v-if="item.required">必填</small>
          <textarea v-model="draft.sections[item.key]" rows="3" :disabled="busy"></textarea>
        </label>
      </div>
      <label class="lab-check"><input v-model="draft.include_record" type="checkbox" :disabled="busy">引用已保存原始读数和步骤</label>
      <fieldset v-if="task.images.length">
        <legend>引用现场照片</legend>
        <label v-for="image in task.images" :key="image.id" class="lab-check">
          <input v-model="draft.file_ids" type="checkbox" :value="image.id" :disabled="busy">{{ image.name }}
        </label>
      </fieldset>
      <div class="controls">
        <button class="secondary" :disabled="busy || !!conflict">保存报告草稿</button>
        <ConfirmAction v-if="task.report.state === 'draft' && (draft.mode === 'pdf' || Object.values(draft.sections).some(Boolean) || draft.file_ids.length || !draft.include_record)"
          label="清空报告草稿" confirm-label="确认清空" message="清空报告正文与附件选择。现场读数和已上传文件仍可使用。"
          :busy="busy || !!conflict" @confirm="removeDraft" />
        <button type="button" class="primary lab-inline" :disabled="busy || !!conflict" @click="showPreview">预览报告</button>
      </div>
    </form>
    <section v-if="preview" class="lab-space">
      <h3 ref="previewHeading" tabindex="-1" class="lab-preview-heading">提交预览</h3>
      <p v-if="preview.missing.length" class="error">请补齐 {{ preview.missing.join('、') }}</p>
      <ReportContent :snapshot="preview.snapshot" :charts="false" />
      <button v-if="!preview.missing.length" class="primary lab-inline" :disabled="busy" @click="submit">确认正式提交</button>
    </section>
  </section>
</template>
