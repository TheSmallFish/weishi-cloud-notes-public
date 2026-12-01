<script setup>
import ReadingChart from './ReadingChart.vue'
import { labPath } from './labApi.js'

defineProps({ snapshot: Object, versionId: Number, charts: { type: Boolean, default: true } })
</script>
<template>
  <article class="lab-inset lab-space">
    <header><h3>{{ snapshot.task_title }}</h3><p class="lab-meta">{{ snapshot.student }} · {{ snapshot.personnel_id }}</p></header>
    <div v-if="snapshot.mode === 'pdf'" class="lab-card lab-head">
      <div><strong>报告正文 PDF</strong><p v-if="snapshot.pdf" class="lab-meta lab-wrap">{{ snapshot.pdf.name }}</p></div>
      <a v-if="snapshot.pdf" class="lab-link"
        :href="labPath + (versionId ? '/versions/' + versionId + '/report.pdf' : '/materials/' + snapshot.pdf.id)">保存原稿 PDF</a>
    </div>
    <div v-else-if="snapshot.definition.sections.length" class="scroll-region scroll-list" role="region" tabindex="0" aria-label="报告正文">
      <div v-for="item in snapshot.definition.sections" :key="item.key">
        <strong>{{ item.label }}</strong><p class="lab-wrap">{{ snapshot.sections[item.key] || '—' }}</p>
      </div>
    </div>
    <section v-if="snapshot.record">
      <h3>实验原始记录</h3>
      <div v-if="snapshot.record.rows.length" class="lab-table-wrap scroll-region" tabindex="0" aria-label="报告原始读数表"><table class="lab-table">
        <thead><tr><th v-for="field in snapshot.definition.fields" :key="field.key">{{ field.label }} {{ field.unit }}</th><th>备注</th></tr></thead>
        <tbody><tr v-for="(row, index) in snapshot.record.rows" :key="index">
          <td v-for="field in snapshot.definition.fields" :key="field.key">{{ row.values[field.key] ?? '—' }}</td><td>{{ row.note }}</td>
        </tr></tbody>
      </table></div>
      <p v-if="snapshot.record.steps.length" class="lab-note">已完成 {{ snapshot.record.steps.map(index => snapshot.definition.steps[index]).join('、') }}</p>
      <p v-if="snapshot.record.notes" class="lab-wrap">{{ snapshot.record.notes }}</p>
      <ReadingChart v-if="charts && versionId" :fields="snapshot.definition.fields" :rows="snapshot.record.rows"
        :export-path="labPath + '/versions/' + versionId + '/chart.svg'" />
    </section>
    <div v-if="snapshot.materials.length" class="scroll-region lab-files" tabindex="0" aria-label="报告照片">
      <figure v-for="file in snapshot.materials" :key="file.id">
        <a :href="labPath + '/materials/' + file.id + (versionId ? '?version_id=' + versionId : '')">
          <img :src="labPath + '/materials/' + file.id + (versionId ? '?version_id=' + versionId : '')" :alt="file.name"></a>
        <figcaption>{{ file.name }}</figcaption>
      </figure>
    </div>
  </article>
</template>
