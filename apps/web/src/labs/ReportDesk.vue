<script setup>
import { FileText, NotebookPen, ReceiptText } from 'lucide-vue-next'
import WorkRow from '../workspace/WorkRow.vue'
import FilePicker, { fileTypes } from '../workspace/FilePicker.vue'
import FeedbackMessage from '../workspace/FeedbackMessage.vue'
import { computed, nextTick, ref } from 'vue'
import ReportContent from './ReportContent.vue'
import ConfirmAction from '../workspace/ConfirmAction.vue'
import { at, lab, labPath, operationKey, upload } from './labApi.js'
import { hasPendingJournal, useLabDraft } from './useLabDraft.js'
import { useLabAction } from './useLabAction.js'

const props = defineProps({ task: Object, login: String })
const emit = defineEmits(['version', 'expired', 'saved', 'files'])
const { run, busy, error, status, showStatus, clearStatus } = useLabAction(() => emit('expired'))
const files = ref(props.task.report_files ?? [])
const prefix = '/tasks/' + props.task.id
const pdfName = id => files.value.find(file => file.id === id)?.name ?? '未选择 PDF'
const preview = ref(null)
const previewHeading = ref(null)
const submitKey = ref('')
const writable = computed(() => props.task.active && !props.task.archived && !props.task.exempt &&
  props.task.status === 'published' && ['draft', 'submitted', 'returned'].includes(props.task.report.state))
const { draft, state, conflict, saving, error: saveError, flush, resolve, clearDraft } = useLabDraft({
  kind: 'report', task: props.task, login: props.login, writable, emit, onEdit: invalidatePreview,
})
defineExpose({ flush, blocked: busy })

function invalidatePreview() {
  preview.value = null
  submitKey.value = ''
  clearStatus()
}

function openVersion(id) {
  return run(async () => {
    if (await flush()) emit('version', id)
  })
}

function save() {
  return run(async () => {
    if (await flush(true)) showStatus('报告草稿已保存。')
  })
}

function removeDraft() {
  return run(async () => {
    if (await clearDraft()) showStatus('报告草稿已清空。')
  })
}

function allowRecord() {
  if (!draft.value.include_record || !hasPendingJournal(props.login, props.task.id)) return true
  invalidatePreview()
  error.value = '本机还有未同步的读数，请先到「现场记录」核对并保存。'
  return false
}

function uploadPdf(file) {
  return run(async () => {
    const saved = await upload(prefix + '/materials', file, { kind: 'report' })
    files.value = [...files.value, saved]
    emit('files', files.value)
    draft.value.pdf_id = saved.id
  }, 'PDF 已上传。预览后可正式提交。')
}
function deletePdf(id) {
  return run(async () => {
    await lab('/materials/' + id, 'DELETE')
    if (draft.value.pdf_id === id) draft.value.pdf_id = null
    files.value = files.value.filter(file => file.id !== id)
    emit('files', files.value)
  }, 'PDF 已删除。')
}

function showPreview() {
  return run(async () => {
    invalidatePreview()
    if (!allowRecord() || !await flush(draft.value.revision === 0)) return
    const result = await lab(prefix + '/report/preview')
    if (result.draft_revision !== draft.value.revision ||
        (draft.value.include_record && result.journal_revision !== props.task.journal.revision)) {
      error.value = '其他页面已更新草稿或读数，请重新进入实验，核对内容后再预览。'
      return
    }
    preview.value = result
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
  if (!preview.value || !allowRecord()) return
  return run(async () => {
    try {
      const response = await lab(prefix + '/report/submit', 'POST', {
        draft_revision: preview.value.draft_revision, journal_revision: preview.value.journal_revision, request_key: submitKey.value,
      })
      invalidatePreview()
      emit('version', response.id)
    } catch (failure) {
      if (failure.code === 'REPORT_PREVIEW_STALE') invalidatePreview()
      throw failure
    }
  }, '已正式提交。')
}
</script>
<template>
  <section class="lab-space">
    <h2>实验报告</h2>
    <FeedbackMessage :message="saveError" kind="error" @dismiss="saveError = ''" />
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
      <div class="controls"><button class="secondary" :disabled="busy" @click="resolve(false)">载入服务端草稿</button>
        <button class="primary lab-inline" :disabled="busy" @click="resolve(true)">继续编辑本机草稿</button></div>
    </section>
    <section class="lab-inset receipts">
      <h3><ReceiptText :size="18" aria-hidden="true" />正式版本与回执</h3>
      <p v-if="!task.versions.length" class="lab-note">暂无正式版本。</p>
      <div v-else class="scroll-region" role="region" tabindex="0" aria-label="报告版本">
        <WorkRow v-for="item in task.versions" :key="item.id" :title="'版本 ' + item.number"
          :subtitle="at(item.submitted_at)" :disabled="busy" @select="openVersion(item.id)">
          <template #leading><span class="work-icon"><FileText :size="18" aria-hidden="true" /></span></template>
          <template #detail><span class="receipt-id">回执 #{{ item.id }}</span></template>
        </WorkRow>
      </div>
    </section>
    <form v-if="writable" class="lab-form" @submit.prevent="save">
      <div class="lab-head">
        <h3>报告正文</h3>
        <span class="lab-state" role="status" aria-label="报告草稿状态">{{ state }}</span>
      </div>
      <div class="report-mode" role="radiogroup" aria-label="报告正文形式">
        <label>
          <input v-model="draft.mode" type="radio" name="report-mode" value="form" :disabled="busy">
          <NotebookPen :size="16" aria-hidden="true" />按栏目填写
        </label>
        <label>
          <input v-model="draft.mode" type="radio" name="report-mode" value="pdf" :disabled="busy">
          <FileText :size="16" aria-hidden="true" />上传自写 PDF
        </label>
      </div>
      <section v-if="draft.mode === 'pdf'" class="lab-inset lab-space" aria-label="PDF 正文">
        <FilePicker label="选择 PDF 文件" :accept="fileTypes.pdf" :disabled="busy" @select="uploadPdf" />
        <label v-if="files.length">本次提交的 PDF
          <select v-model="draft.pdf_id" :disabled="busy">
            <option :value="null">请选择上传的 PDF</option>
            <option v-for="file in files" :key="file.id" :value="file.id">{{ file.name }}</option>
          </select>
        </label>
        <div v-if="draft.pdf_id" class="controls">
          <a class="lab-link" :href="labPath + '/materials/' + draft.pdf_id">保存选中的 PDF</a>
          <ConfirmAction label="删除选中的 PDF" message="删除这份已上传的 PDF？正式版本和已保存草稿引用的文件会保留。"
            :busy="busy || saving" @confirm="deletePdf(draft.pdf_id)" />
        </div>
        <p v-if="task.definition.require_record" class="lab-note">此实验还需引用至少一条现场读数。</p>
      </section>
      <div v-else class="scroll-region scroll-list" tabindex="0" aria-label="报告正文各节">
        <label v-for="item in task.definition.sections" :key="item.key">
          {{ item.label }} <small v-if="item.required" class="required">必填</small>
          <textarea v-model="draft.sections[item.key]" rows="3" :disabled="busy"></textarea>
        </label>
      </div>
      <label class="lab-check"><input v-model="draft.include_record" type="checkbox" :disabled="busy">引用已保存原始读数和步骤</label>
      <fieldset v-if="task.images.length" class="scroll-region">
        <legend>引用现场照片</legend>
        <label v-for="image in task.images" :key="image.id" class="lab-check">
          <input v-model="draft.file_ids" type="checkbox" :value="image.id" :disabled="busy">{{ image.name }}
        </label>
      </fieldset>
      <div class="controls">
        <button class="secondary" :disabled="busy || !!conflict">保存报告草稿</button>
        <ConfirmAction v-if="task.report.state === 'draft' && (draft.mode === 'pdf' || Object.values(draft.sections).some(Boolean) || draft.file_ids.length || !draft.include_record)"
          label="清空报告草稿" confirm-label="确认清空" message="清空报告正文与附件选择。现场读数和已上传文件仍可使用。"
          :busy="busy || saving || !!conflict" @confirm="removeDraft" />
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

<style scoped>
.receipts h3 { display: flex; align-items: center; gap: 7px; margin-bottom: 6px; }
.receipts h3 svg, .receipt-id { color: var(--accent); }
.receipt-id { font-size: 13px; font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
.receipts .work-item:focus-visible { outline-offset: -3px; }
.report-mode {
  display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 4px; padding: 4px;
  border-radius: 15px; background: var(--segment-fill);
}
.report-mode label {
  display: flex; position: relative; gap: 5px; justify-content: center; align-items: center;
  min-height: 44px; padding: 4px; border-radius: 11px; cursor: pointer; font-size: 13px;
}
.report-mode label:has(:checked) { color: var(--accent); background: var(--paper); box-shadow: var(--segment-shadow); }
.report-mode label:has(:focus-visible) { outline: 2px solid var(--accent); }
.report-mode input { position: absolute; inset: 0; height: 100%; min-height: 0; margin: 0; opacity: 0; cursor: pointer; }
.report-mode label:has(:disabled) { opacity: .65; }
.required { color: var(--error-text); font-weight: 500; }
@media (max-width: 360px) {
  .report-mode svg { display: none; }
  .receipt-id { font-size: 12px; }
}
</style>
