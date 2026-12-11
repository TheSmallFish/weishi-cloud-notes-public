<script setup>
import FeedbackMessage from '../workspace/FeedbackMessage.vue'
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import ReadingChart from './ReadingChart.vue'
import ConfirmAction from '../workspace/ConfirmAction.vue'
import { at, explain, lab, labPath, upload } from './labApi.js'

const props = defineProps({ task: Object, login: String })
const emit = defineEmits(['refresh', 'expired'])
const storageKey = 'weishi/journal/' + props.login + '/' + props.task.id
const SAVE_DELAY_MS = 2_000
const copy = (data) => JSON.parse(JSON.stringify(data))
const record = ref(copy(props.task.journal))
const writable = computed(() => props.task.active && !props.task.archived && props.task.status === 'published')
const atReadingLimit = computed(() => record.value.rows.length >= props.task.journal_row_limit)
const overReadingLimit = computed(() => record.value.rows.length > props.task.journal_row_limit)
let restored = false
try {
  const local = localStorage.getItem(storageKey)
  if (writable.value && local) { record.value = JSON.parse(local); restored = true }
} catch {}
const conflict = ref(null)
const busy = ref(false)
const state = ref(restored ? '已恢复本机草稿' : record.value.saved_at ? '已保存 ' + at(record.value.saved_at) : '尚未保存')
const error = ref('')
const file = ref(null)
const photoPreview = ref('')
const photoUploadPanel = ref(null)
const uploading = ref(false)
const readingsTable = ref(null)
let version = 0
let timer
let updateFromServer = false

function persist() {
  try { localStorage.setItem(storageKey, JSON.stringify(record.value)) } catch {}
}
function clearLocal() {
  try { localStorage.removeItem(storageKey) } catch {}
}
function schedule() {
  clearTimeout(timer)
  if (writable.value && !conflict.value) timer = setTimeout(save, SAVE_DELAY_MS)
}
watch(record, () => {
  if (updateFromServer || !writable.value) return
  version += 1
  state.value = '待保存'
  persist()
  schedule()
}, { deep: true, flush: 'sync' })

async function save() {
  if (busy.value || !writable.value || conflict.value || overReadingLimit.value) return
  clearTimeout(timer)
  busy.value = true
  state.value = '正在保存…'
  error.value = ''
  const sentAt = version
  const payload = copy(record.value)
  payload.rows = payload.rows.map((row) => ({
    note: row.note, values: Object.fromEntries(Object.entries(row.values).map(([key, value]) => [key, value === '' ? null : value])),
  }))
  try {
    const saved = await lab('/tasks/' + props.task.id + '/journal', 'PUT', payload)
    updateFromServer = true
    if (version === sentAt) {
      record.value = saved
      clearLocal()
      state.value = '已保存 ' + at(saved.saved_at)
    } else {
      record.value.revision = saved.revision
      persist()
      state.value = '待保存'
      schedule()
    }
  } catch (failure) {
    if (failure.code === 'JOURNAL_CONFLICT') conflict.value = failure.detail.server
    if (failure.code === 'SESSION_EXPIRED') emit('expired')
    state.value = '本机草稿待同步'
    error.value = explain(failure)
  } finally {
    updateFromServer = false
    busy.value = false
  }
}
function resolve(keepLocal) {
  const server = conflict.value
  conflict.value = null
  error.value = ''
  updateFromServer = true
  if (keepLocal) record.value.revision = server.revision
  else record.value = server
  updateFromServer = false
  if (keepLocal) { persist(); save() }
  else { clearLocal(); state.value = '已载入服务端记录' }
}
async function add() {
  if (!writable.value || atReadingLimit.value) return
  record.value.rows.push({ values: Object.fromEntries(props.task.definition.fields.map((field) => [field.key, null])), note: '' })
  await nextTick()
  const table = readingsTable.value
  table?.querySelector('tbody tr:last-child input')?.focus({ preventScroll: true })
  if (table) table.scrollTop = table.scrollHeight
}
async function choose(event) {
  const selected = event.target.files[0]
  event.target.value = ''
  if (!selected || uploading.value) return
  if (photoPreview.value) URL.revokeObjectURL(photoPreview.value)
  file.value = selected
  photoPreview.value = URL.createObjectURL(selected)
  await nextTick()
  photoUploadPanel.value?.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' })
}
async function send() {
  if (!file.value || uploading.value) return
  uploading.value = true
  error.value = ''
  try {
    await upload('/tasks/' + props.task.id + '/materials', file.value, { kind: 'journal' })
    file.value = null
    URL.revokeObjectURL(photoPreview.value)
    photoPreview.value = ''
    emit('refresh')
  } catch (failure) {
    if (failure.code === 'SESSION_EXPIRED') emit('expired')
    error.value = explain(failure)
  } finally { uploading.value = false }
}
async function removePhoto(id) {
  if (uploading.value) return
  uploading.value = true
  error.value = ''
  try {
    await lab('/materials/' + id, 'DELETE')
    emit('refresh')
  } catch (failure) {
    if (failure.code === 'SESSION_EXPIRED') emit('expired')
    error.value = explain(failure)
  } finally { uploading.value = false }
}

if (restored) schedule()
onBeforeUnmount(() => {
  clearTimeout(timer)
  if (photoPreview.value) URL.revokeObjectURL(photoPreview.value)
})
</script>

<template>
  <section class="lab-space">
    <div class="lab-head"><h2>实验原始记录</h2><span class="lab-state" role="status">{{ state }}</span></div>
    <FeedbackMessage :message="error" kind="error" @dismiss="error = ''" />
    <section v-if="conflict" class="lab-inset">
      <h3>核对两个草稿</h3>
      <div class="lab-two">
        <div><strong>本机</strong><p>{{ record.rows.length }} 条读数 · {{ record.steps.length }} 个已完成步骤</p>
          <p v-for="(row, index) in record.rows" :key="index">{{ Object.values(row.values).join(' / ') }} · {{ row.note }}</p><p>{{ record.notes }}</p></div>
        <div><strong>服务端</strong><p>{{ conflict.rows.length }} 条读数 · {{ conflict.steps.length }} 个已完成步骤</p>
          <p v-for="(row, index) in conflict.rows" :key="index">{{ Object.values(row.values).join(' / ') }} · {{ row.note }}</p><p>{{ conflict.notes }}</p></div>
      </div>
      <div class="controls"><button class="secondary" @click="resolve(false)">载入服务端记录</button>
        <button class="primary lab-inline" @click="resolve(true)">使用本机记录</button></div>
    </section>
    <section v-if="task.definition.steps.length" class="lab-form">
      <h3>个人步骤清单</h3>
      <div class="scroll-region scroll-list" tabindex="0" aria-label="实验步骤">
        <label v-for="(step, index) in task.definition.steps" :key="index" class="lab-check">
          <input v-model="record.steps" type="checkbox" :value="index" :disabled="!writable">{{ step }}
        </label>
      </div>
    </section>
    <div ref="readingsTable" class="lab-table-wrap scroll-region" tabindex="0" aria-label="原始读数表"><table class="lab-table">
      <thead><tr><th v-for="field in task.definition.fields" :key="field.key">{{ field.label }} {{ field.unit }}</th><th>备注</th><th v-if="writable">操作</th></tr></thead>
      <tbody>
        <tr v-for="(row, index) in record.rows" :key="index">
          <td v-for="field in task.definition.fields" :key="field.key">
            <input v-if="writable" v-model.number="row.values[field.key]" type="number" step="any" :aria-label="field.label">
            <template v-else>{{ row.values[field.key] }}</template>
          </td>
          <td><input v-if="writable" v-model="row.note" aria-label="本行备注"><template v-else>{{ row.note }}</template></td>
          <td v-if="writable" class="lab-reading-operation"><button class="quiet" @click="record.rows.splice(index, 1)">移除</button></td>
        </tr>
      </tbody>
    </table></div>
    <label>实验备注<textarea v-model="record.notes" rows="3" :disabled="!writable"
      placeholder="记录测量条件、异常情况或补充说明"></textarea></label>
    <div class="controls">
      <div v-if="writable" class="lab-reading-actions">
        <button class="secondary" :disabled="atReadingLimit" aria-describedby="journal-reading-limit" @click="add">新增读数</button>
        <span id="journal-reading-limit" class="lab-note" role="status">
          {{ record.rows.length }}/{{ task.journal_row_limit }} 行
          <template v-if="overReadingLimit">，请移除超出上限的读数后保存。</template>
          <template v-else-if="atReadingLimit">，已达上限。</template>
        </span>
      </div>
      <button v-if="writable" class="primary lab-inline" :disabled="busy || !!conflict || overReadingLimit" @click="save">保存记录</button>
      <a class="lab-link" :href="labPath + '/tasks/' + task.id + '/readings.csv'">导出已保存读数 CSV</a>
    </div>
    <ReadingChart :fields="task.definition.fields" :rows="record.rows" :export-path="labPath + '/tasks/' + task.id + '/chart.svg'" />
    <section class="lab-inset lab-upload">
      <h3>现场照片</h3>
      <div v-if="writable" class="lab-chips">
        <label>拍照<input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" :disabled="uploading" @change="choose"></label>
        <label>选择图片<input type="file" accept="image/jpeg,image/png,image/webp" :disabled="uploading" @change="choose"></label>
      </div>
      <div v-if="file" ref="photoUploadPanel" class="lab-files lab-photo-preview"><figure><img :src="photoPreview" alt="待上传图片预览"><figcaption>{{ file.name }}</figcaption></figure>
        <button class="secondary" :disabled="uploading" @click="send">{{ uploading ? '正在上传…' : '上传或重试' }}</button></div>
      <div class="scroll-region lab-files" tabindex="0" aria-label="实验照片">
        <figure v-for="item in task.images" :key="item.id"><a :href="labPath + '/materials/' + item.id">
          <img :src="labPath + '/materials/' + item.id" :alt="item.name"></a><figcaption>{{ item.name }}</figcaption>
          <ConfirmAction v-if="writable" label="删除照片" :message="'删除「' + item.name + '」？'"
            :busy="uploading" @confirm="removePhoto(item.id)" />
        </figure>
      </div>
    </section>
  </section>
</template>
