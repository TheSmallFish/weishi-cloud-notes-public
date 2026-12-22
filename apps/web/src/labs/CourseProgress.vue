<script setup>
import { computed, onMounted, ref } from 'vue'
import ExportFile from '../workspace/ExportFile.vue'
import FeedbackMessage from '../workspace/FeedbackMessage.vue'
import PagedList, { TABLE_PAGE_SIZE } from '../workspace/PagedList.vue'
import LabState from './LabState.vue'
import { lab, labPath } from './labApi.js'
import { useLabAction } from './useLabAction.js'

const props = defineProps({ courseId: { type: Number, required: true } })
const emit = defineEmits(['expired'])
const { busy, error, run } = useLabAction(() => emit('expired'))
const scope = ref('all')
const summary = ref(null)
const exporting = ref(false)
const prefix = '/courses/' + props.courseId + '/progress'
const query = computed(() => '?' + new URLSearchParams({ scope: scope.value }))
const downloadUrl = computed(() => labPath + prefix + '.csv' + query.value)

function load() {
  return run(async () => {
    summary.value = null
    summary.value = await lab(prefix + query.value)
  })
}

onMounted(load)
</script>

<template>
  <section class="lab-space" aria-label="课程汇总">
    <div class="controls">
      <label>成员范围
        <select v-model="scope" :disabled="busy || exporting" @change="load">
          <option value="all">全部成员</option>
          <option value="active">在课成员</option>
          <option value="historical">历史成员</option>
        </select>
      </label>
      <ExportFile :key="scope" :href="downloadUrl" filename="课程汇总.csv" label="导出课程汇总 CSV"
        :disabled="busy || !summary" @pending="exporting = $event" @expired="emit('expired')" />
    </div>
    <FeedbackMessage :message="error" kind="error" @dismiss="error = ''" />
    <p v-if="busy" class="lab-note" role="status">正在加载课程汇总…</p>
    <button v-else-if="!summary" class="secondary" type="button" @click="load">重新加载汇总</button>
    <template v-if="summary">
      <div class="lab-chips" aria-label="课程统计">
        <span class="lab-state">成员 {{ summary.members }} 人</span>
        <span class="lab-state">适用 {{ summary.counts.applicable }} 人次</span>
        <span class="lab-state">待交 {{ summary.counts.owed }} 人次</span>
        <span class="lab-state">已公布成绩 {{ summary.grade_samples }} 份</span>
        <span class="lab-state">无已公布成绩 {{ summary.ungraded }} 人次</span>
        <span class="lab-state">报告均分 {{ summary.average === null ? '—' : summary.average.toFixed(2) }}</span>
        <span class="lab-state">已记录考勤 {{ summary.attendance_recorded }}</span>
        <span class="lab-state">考勤待核实 {{ summary.counts.unverified }}</span>
        <span class="lab-state">课次待结束 {{ summary.attendance_pending }}</span>
      </div>
      <p class="lab-note">待交只统计在课且账号启用、应交但尚未首次提交的学生。已撤销的实验和已归档的课程保留成绩，待交为零。均分包含已公布的零分。</p>
      <p v-if="!summary.tasks.length" class="lab-note">当前课程暂无已发布或已撤销的实验。</p>
      <PagedList :items="summary.tasks" :size="TABLE_PAGE_SIZE" :reset-key="scope" label="课程实验汇总分页"
        v-slot="{ rows }">
        <div class="lab-table-wrap scroll-region" tabindex="0" aria-label="按实验汇总">
          <table class="lab-table">
            <thead><tr><th scope="col">实验</th><th scope="col">适用人次</th><th scope="col">待交人次</th>
              <th scope="col">已公布成绩</th><th scope="col">无已公布成绩</th><th scope="col">报告均分</th>
              <th scope="col">考勤待核实</th></tr></thead>
            <tbody><tr v-for="task in rows" :key="task.id">
              <th scope="row">{{ task.title }} <LabState v-if="task.status === 'withdrawn'" :state="task.status" /></th>
              <td>{{ task.counts.applicable }}</td><td>{{ task.counts.owed }}</td>
              <td>{{ task.grade_samples }}</td><td>{{ task.ungraded }}</td>
              <td>{{ task.average === null ? '—' : task.average.toFixed(2) }}</td><td>{{ task.counts.unverified }}</td>
            </tr></tbody>
          </table>
        </div>
      </PagedList>
    </template>
  </section>
</template>
