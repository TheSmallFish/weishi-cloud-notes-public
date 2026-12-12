<script setup>
import FeedbackMessage from '../workspace/FeedbackMessage.vue'
import { computed, nextTick, onBeforeUnmount, ref } from 'vue'
import ReadingChart from './ReadingChart.vue'
import ConfirmAction from '../workspace/ConfirmAction.vue'
import { explain, lab, labPath, upload } from './labApi.js'
import { useLabDraft } from './useLabDraft.js'

const props = defineProps({ task: Object, login: String })
const emit = defineEmits(['refresh', 'expired', 'saved'])
const writable = computed(() => props.task.active && !props.task.archived && props.task.status === 'published')
const { draft: record, state, conflict, saving: busy, error: saveError, flush, resolve } = useLabDraft({
  kind: 'journal', task: props.task, login: props.login, writable, emit,
  validate: data => data.rows.length > props.task.journal_row_limit ? '请移除超出上限的读数后保存。' : '',
  prepare(data) {
    for (const row of data.rows) {
      for (const field of Object.keys(row.values)) {
        if (row.values[field] === '') row.values[field] = null
      }
    }
    return data
  },
})
const atReadingLimit = computed(() => record.value.rows.length >= props.task.journal_row_limit)
const overReadingLimit = computed(() => record.value.rows.length > props.task.journal_row_limit)
const error = ref('')
const file = ref(null)
const photoPreview = ref('')
const photoUploadPanel = ref(null)
const uploading = ref(false)
const readingsTable = ref(null)
defineExpose({ flush, blocked: uploading })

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

onBeforeUnmount(() => {
  if (photoPreview.value) URL.revokeObjectURL(photoPreview.value)
})
</script>

<template>
  <section class="lab-space">
    <div class="lab-head"><h2>实验原始记录</h2><span class="lab-state" role="status">{{ state }}</span></div>
    <FeedbackMessage :message="saveError" kind="error" @dismiss="saveError = ''" />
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
      <button v-if="writable" class="primary lab-inline" :disabled="busy || !!conflict || overReadingLimit" @click="flush(true)">保存记录</button>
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
