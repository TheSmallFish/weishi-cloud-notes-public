<script setup>
import { ref } from 'vue'
import FeedbackMessage from '../workspace/FeedbackMessage.vue'
import PagedList from '../workspace/PagedList.vue'
import { labPath, upload } from './labApi.js'
import { useLabAction } from './useLabAction.js'

const props = defineProps({ target: { type: String, required: true } })
const emit = defineEmits(['imported', 'expired'])
const { busy, error, run } = useLabAction(() => emit('expired'))
const issues = ref([])

function importFile(event) {
  const file = event.target.files[0]
  event.target.value = ''
  if (!file) return
  issues.value = []
  return run(async () => {
    try {
      const batch = await upload('/quiz-bank/import', file, { target: props.target })
      emit('imported', batch)
    } catch (failure) {
      issues.value = failure.detail?.rows ?? []
      throw failure
    }
  })
}
</script>

<template>
  <div class="lab-inset lab-space">
    <div class="controls">
      <a class="lab-link" :href="labPath + '/quiz-bank/template.csv'">下载单选题模板</a>
      <label class="lab-upload">
        {{ target === 'bank' ? '导入题库' : '导入本次小测' }}
        <input type="file" accept=".csv,.xlsx" :disabled="busy"
          :aria-label="target === 'bank' ? '导入题库表格' : '导入本次小测表格'" @change="importFile">
      </label>
    </div>
    <p class="lab-note">上传填写好的 UTF-8 CSV 或 XLSX。每行一题，选项从 A 连续填写，正确选项填字母。</p>
    <FeedbackMessage :message="error" kind="error" @dismiss="error = ''" />
    <PagedList v-if="issues.length" :items="issues" label="导入错误分页" v-slot="{ rows }">
      <ul class="lab-note">
        <li v-for="row in rows" :key="row.row">第 {{ row.row }} 行 · {{ row.problems.join('、') }}</li>
      </ul>
    </PagedList>
  </div>
</template>
