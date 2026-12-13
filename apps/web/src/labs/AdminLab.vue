<script setup>
import FilePicker, { fileTypes } from '../workspace/FilePicker.vue'
import { confirmBatch } from '../api/request.js'
import FeedbackMessage from '../workspace/FeedbackMessage.vue'
import PagedList, { TABLE_PAGE_SIZE } from '../workspace/PagedList.vue'
import ConfirmAction from '../workspace/ConfirmAction.vue'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { ChevronRight, ClipboardList, Download, FileSpreadsheet, Layers, Upload } from 'lucide-vue-next'
import SectionTabs from '../workspace/SectionTabs.vue'
import DefinitionForm from './DefinitionForm.vue'
import { at, fileSize, lab, labPath, upload } from './labApi.js'
import { useLabAction } from './useLabAction.js'

const props = defineProps({ initialBatch: Number })
const emit = defineEmits(['expired'])
const { busy, error, status, run, clearStatus } = useLabAction(() => emit('expired'))
const tab = ref('imports')
const category = ref('people')
const term = ref('')
const file = ref(null)
const limits = ref(null)
const confirming = ref(false)
const current = ref(null)
const errorsOnly = ref(false)
const previewRows = computed(() => {
  const rows = current.value?.rows ?? []
  return errorsOnly.value ? rows.filter(row => row.action === 'error') : rows
})
watch(() => current.value?.id, () => { errorsOnly.value = false })
const history = ref([])
const nextBefore = ref(null)
const previewPanel = ref(null)
const tabs = [
  { id: 'imports', label: '批量导入', icon: FileSpreadsheet },
  { id: 'templates', label: '实验模板', icon: Layers },
]
const templates = ref([])
const editing = ref(null)
const categoryLabels = { people: '人员', courses: '课程', teachers: '授课关系', roster: '学生名册' }
const actionLabels = { new: '新增', change: '变更', same: '相同', error: '错误' }
const help = {
  people: '角色填写「学生」「教师」或「管理员」，多个角色用顿号分隔。状态填写「启用」或「停用」。',
  courses: '教师账号填写教师登录时使用的账号。加入方式填写「开放选课」「课程码加入」或「暂不开放」。',
  teachers: '填写已有课程的编号，以及要负责该课程的教师账号。',
  roster: '填写课程编号和学生登录时使用的账号。「是否在课」填写「是」或「否」。',
}

async function loadHistory(before = null) {
  const result = await lab('/imports?summary=true' + (before ? '&before=' + before : ''))
  history.value = before ? [...history.value, ...result.items] : result.items
  nextBefore.value = result.next_before
}
async function refresh() {
  await loadHistory()
  const [availableTemplates, configuredLimits] = await Promise.all([lab('/templates'), lab('/limits')])
  templates.value = availableTemplates
  limits.value = configuredLimits
}
function selectBatch(id) {
  return run(async () => {
    current.value = await lab('/imports/' + id)
    await nextTick()
    previewPanel.value?.scrollIntoView({ block: 'nearest' })
    previewPanel.value?.focus({ preventScroll: true })
  })
}
const fieldName = (field) => current.value?.field_labels?.[field.split('.')[0]] ?? field
const batchStatus = (batch) => batch.status === 'confirmed' ? '已写入' : batch.counts.error ? '有错误' : '待确认'
watch(category, () => { file.value = null; current.value = null })
function chooseFile(selected) {
  file.value = selected
  current.value = null
}

function preview() {
  current.value = null
  return run(async () => {
    current.value = await upload('/imports', file.value, { category: category.value, term: term.value.trim() })
    await loadHistory()
  }, '预检完成。')
}

function confirm() {
  return run(async () => {
    confirming.value = true
    try {
      current.value = await confirmBatch(labPath + '/imports/' + current.value.id + '/confirm')
      await loadHistory()
    } finally {
      confirming.value = false
    }
  }, '已写入本批数据。')
}

function discardPreview(id) {
  return run(async () => {
    await lab('/imports/' + id, 'DELETE')
    current.value = null
    await loadHistory()
  }, '已删除导入预检。')
}

function removeTemplate(id) {
  return run(async () => {
    await lab('/templates/' + id, 'DELETE')
    if (editing.value?.id === id) editing.value = null
    templates.value = await lab('/templates')
  }, '已删除实验模板。')
}

function saveTemplate(body) {
  return run(async () => {
    const id = editing.value?.id
    await lab('/templates' + (id ? '/' + id : ''), id ? 'PUT' : 'POST', body)
    editing.value = null
    templates.value = await lab('/templates')
  }, '已保存实验模板。')
}

onMounted(async () => {
  await run(refresh)
  if (props.initialBatch) selectBatch(props.initialBatch)
})
</script>

<template>
  <section class="lab-space">
    <header class="lab-head"><h1>基础数据管理</h1></header>
    <SectionTabs :items="tabs" :active="tab" label="基础数据" @select="tab = $event" />
    <FeedbackMessage :message="status" @dismiss="clearStatus" />
    <FeedbackMessage :message="error" kind="error" @dismiss="error = ''" />
    <template v-if="tab === 'imports'">
      <div class="import-layout">
      <form class="lab-form work-panel import-form" @submit.prevent="preview">
        <h2><Upload :size="18" aria-hidden="true" />上传导入文件</h2>
        <div class="form-line">
          <label>类别<select v-model="category"><option v-for="(label, key) in categoryLabels" :key="key" :value="key">{{ label }}</option></select></label>
          <label>目标学期<input v-model="term" required></label>
        </div>
        <p class="lab-note">{{ help[category] }}</p>
        <p v-if="limits" class="lab-note">每批最多 {{ limits.import_rows }} 行，单个文件不超过 {{ fileSize(limits.import_bytes) }}。</p>
        <FilePicker :key="category" label="CSV 或 XLSX 文件" :accept="fileTypes.spreadsheet" required
          :disabled="busy" :file="file" @select="chooseFile" />
        <div class="controls">
          <a class="lab-link import-download" :href="labPath + '/imports/template?category=' + category"><Download :size="16" aria-hidden="true" />下载中文模板</a>
          <button class="primary lab-inline" :disabled="busy || !file">预检</button>
        </div>
      </form>
      <section class="work-panel import-history" aria-labelledby="import-history-title">
        <div class="work-panel__header"><h2 id="import-history-title"><ClipboardList :size="19" aria-hidden="true" />导入记录</h2></div>
        <p v-if="!history.length" class="lab-note">暂无导入记录。</p>
        <div v-else class="import-history__list" tabindex="0" aria-label="滚动查看导入记录">
          <button v-for="batch in history" :key="batch.id" class="import-history__row" type="button"
            :aria-pressed="current?.id === batch.id" :disabled="busy" @click="selectBatch(batch.id)">
            <span><strong>{{ categoryLabels[batch.category] }} <span class="import-batch-id">#{{ batch.id }}</span></strong><small>{{ batch.term }} · {{ at(batch.created_at) }}</small></span>
            <span class="lab-state" :data-error="Boolean(batch.counts.error)">{{ batchStatus(batch) }}</span>
            <ChevronRight :size="16" aria-hidden="true" />
          </button>
          <button v-if="nextBefore" class="secondary import-history__more" type="button" :disabled="busy"
            @click="run(() => loadHistory(nextBefore))">加载更早记录</button>
        </div>
      </section>
      </div>
      <section v-if="current" ref="previewPanel" tabindex="-1" class="lab-inset">
        <div class="lab-head"><h2>批次 {{ current.id }} · {{ categoryLabels[current.category] }}</h2>
          <span class="lab-state">{{ batchStatus(current) }}</span></div>
        <div class="lab-chips"><span v-for="(count, key) in current.counts" :key="key">{{ actionLabels[key] }} {{ count }}</span></div>
        <label v-if="current.counts.error" class="lab-check">
          <input v-model="errorsOnly" type="checkbox"> 只看错误
        </label>
        <PagedList :items="previewRows" :size="TABLE_PAGE_SIZE" label="预检明细分页"
          :reset-key="current.id + ':' + errorsOnly" v-slot="{ rows }">
          <div :key="rows[0].row" class="lab-table-wrap scroll-region" tabindex="0" aria-label="导入预检明细">
            <table class="lab-table">
              <thead><tr><th>行号</th><th>标识</th><th>结果</th><th>预检内容</th></tr></thead>
              <tbody><tr v-for="row in rows" :key="row.row">
                <td>{{ row.row }}</td><td>{{ row.identity }}</td><td>{{ actionLabels[row.action] }}</td>
                <td>
                  <p v-for="item in row.errors" :key="item.field + item.message">{{ fieldName(item.field) }} · {{ item.message }}</p>
                  <details v-if="!row.errors.length"><summary>查看字段</summary>
                    <template v-for="(value, field) in row.input" :key="field">
                      <p v-if="field !== 'personnel_id' || value !== row.input.login_name">{{ fieldName(field) }} · {{ value }}</p>
                    </template>
                    <p v-if="row.before" class="lab-note">现有 {{ row.before.display_name ?? row.before.name }}</p>
                  </details>
                </td>
              </tr></tbody>
            </table>
          </div>
        </PagedList>
        <div class="controls">
          <button v-if="current.status === 'preview' && !current.counts.error" class="primary lab-inline" :disabled="busy" @click="confirm">{{ confirming ? '正在写入整批数据…' : '确认整批写入' }}</button>
          <a v-if="current.counts.error" class="lab-link" :href="labPath + '/imports/' + current.id + '/errors.csv'">下载错误清单</a>
          <ConfirmAction v-if="current.status === 'preview'" :key="current.id" label="删除预检"
            message="删除此预检批次及其校验结果？" :busy="busy" @confirm="discardPreview(current.id)" />
        </div>
      </section>
    </template>
    <template v-else>
      <div class="lab-head">
        <p class="lab-note">教师可在课程的「实验与待办」中选用模板，核对生成的草稿后发布。</p>
        <button class="primary lab-inline" @click="editing = {}">创建实验模板</button>
      </div>
      <DefinitionForm v-if="editing" :key="editing.id ?? 'new'" :initial="editing" :busy="busy" template @save="saveTemplate" @cancel="editing = null" />
      <p v-if="!templates.length && !editing" class="lab-note">暂无实验模板。</p>
      <PagedList :items="templates" label="实验模板分页" v-slot="{ rows }">
        <div v-for="item in rows" :key="item.id" class="lab-card lab-head">
          <div><h3>{{ item.title }}</h3><p class="lab-note">{{ at(item.updated_at) }}</p></div>
          <div class="controls">
            <button class="secondary" @click="editing = item">编辑模板</button>
            <ConfirmAction label="删除模板" :message="'删除「' + item.title + '」？已生成的实验任务及其内容会保留。'"
              :busy="busy" @confirm="removeTemplate(item.id)" />
          </div>
        </div>
      </PagedList>
    </template>
  </section>
</template>

<style scoped>
.import-layout { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr)); gap: var(--dashboard-gap); align-items: start; }
.import-form { margin: 0; padding: clamp(13px, 1.55vw, 22px); }
.import-form h2 { display: flex; align-items: center; gap: 9px; }
.import-form h2 svg, .import-history__row > svg { color: var(--accent); }
.import-download { display: inline-flex; align-items: center; gap: 6px; }
.import-history__list { max-height: clamp(180px, 38vh, 340px); overflow-y: auto; overscroll-behavior: contain; scrollbar-width: thin; }
.import-history__row { display: grid; grid-template-columns: minmax(0,1fr) auto auto; align-items: center; gap: 8px; min-height: 56px; padding: 9px 6px; width: 100%; background: none; border: 0; border-bottom: 1px solid var(--line); color: var(--ink); text-align: left; }
.import-history__row:hover, .import-history__row[aria-pressed='true'] { background: var(--sky); border-radius: 7px; }
.import-batch-id { color: var(--muted); font-size: 12px; font-weight: 550; }
.import-history__row small { display: block; color: var(--muted); overflow-wrap: anywhere; }
.import-history__row [data-error='true'] { color: var(--error-text); background: var(--error-bg); }
.import-history__more { margin-top: 10px; }
@media (max-width: 760px) { .import-history__list { max-height: 218px; } }
</style>
