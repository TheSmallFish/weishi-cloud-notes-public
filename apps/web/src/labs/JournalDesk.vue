<script setup>
import ExportFile from '../workspace/ExportFile.vue'
import FilePicker, { fileTypes } from '../workspace/FilePicker.vue'
import ReadingTable from './ReadingTable.vue'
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
  readingsTable.value?.focusLast()
}
async function choose(selected) {
  if (uploading.value) return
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
      <div class="lab-head">
        <h3>个人步骤清单</h3>
        <span class="lab-meta">已完成 {{ record.steps.length }} / {{ task.definition.steps.length }}</span>
      </div>
      <progress class="step-progress" aria-label="实验步骤完成情况" :max="task.definition.steps.length" :value="record.steps.length"></progress>
      <div class="scroll-region scroll-list" tabindex="0" aria-label="实验步骤">
        <label v-for="(step, index) in task.definition.steps" :key="index" class="lab-check">
          <input v-model="record.steps" type="checkbox" :value="index" :disabled="!writable">{{ step }}
        </label>
      </div>
    </section>
    <ReadingTable ref="readingsTable" :fields="task.definition.fields" :rows="record.rows" :editable="writable"
      @remove="record.rows.splice($event, 1)">
      <template v-if="writable" #value="{ row, field }">
        <input v-model.number="row.values[field.key]" type="number" step="any" :aria-label="field.label">
      </template>
      <template v-if="writable" #note="{ row }">
        <input v-model="row.note" aria-label="本行备注">
      </template>
    </ReadingTable>
    <div v-if="writable" class="lab-reading-actions">
      <button class="secondary" :disabled="atReadingLimit" aria-describedby="journal-reading-limit" @click="add">新增读数</button>
      <span id="journal-reading-limit" class="lab-note" role="status">
        {{ record.rows.length }}/{{ task.journal_row_limit }} 行
        <template v-if="overReadingLimit">，请移除超出上限的读数后保存。</template>
        <template v-else-if="atReadingLimit">，已达上限。</template>
      </span>
    </div>
    <label>实验备注<textarea v-model="record.notes" rows="3" :disabled="!writable"
      placeholder="记录测量条件、异常情况或补充说明"></textarea></label>
    <div class="controls">
      <button v-if="writable" class="primary lab-inline" :disabled="busy || !!conflict || overReadingLimit" @click="flush(true)">保存记录</button>
      <ExportFile :href="labPath + '/tasks/' + task.id + '/readings.csv'" label="导出已保存读数 CSV"
        :filename="'实验读数-' + task.id + '.csv'" @expired="emit('expired')" />
    </div>
    <ReadingChart :fields="task.definition.fields" :rows="record.rows" :export-path="labPath + '/tasks/' + task.id + '/chart.svg'" />
    <section class="lab-inset lab-space">
      <h3>现场照片</h3>
      <div v-if="writable" class="lab-chips">
        <FilePicker label="拍照" :accept="fileTypes.images" capture="environment" :disabled="uploading" @select="choose" />
        <FilePicker label="选择图片" :accept="fileTypes.images" :disabled="uploading" @select="choose" />
      </div>
      <div v-if="file" ref="photoUploadPanel" class="lab-files lab-photo-preview"><figure><img :src="photoPreview" alt="待上传图片预览"><figcaption>{{ file.name }}</figcaption></figure>
        <button class="secondary" :disabled="uploading" @click="send">{{ uploading ? '正在上传…' : '上传照片' }}</button></div>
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

<style scoped>
.step-progress { width: 100%; height: 6px; border: 0; border-radius: 6px; overflow: hidden; accent-color: var(--accent); }
.step-progress::-webkit-progress-bar { background: var(--segment-fill); }
.step-progress::-webkit-progress-value { background: var(--accent); }
.lab-reading-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 12px; }
</style>
