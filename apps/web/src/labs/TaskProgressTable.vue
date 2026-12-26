<script setup>
import LabState from './LabState.vue'

defineProps({ rows: { type: Array, required: true } })
</script>

<template>
  <div class="task-progress">
    <div class="progress-wrap lab-table-wrap scroll-region" role="region" tabindex="0" aria-label="实验进度表">
      <table class="progress-table lab-table" role="table">
        <thead role="rowgroup">
          <tr role="row">
            <th scope="col">学生</th>
            <th scope="col">考勤</th>
            <th scope="col">小测</th>
            <th scope="col">报告</th>
            <th scope="col">已公布成绩</th>
          </tr>
        </thead>
        <tbody role="rowgroup">
          <tr v-for="row in rows" :key="row.personnel_id" role="row">
            <th class="progress-student" scope="row" role="rowheader">
              {{ row.student }}<small v-if="row.historical">历史成员</small>
            </th>
            <td class="progress-attendance" role="cell">
              <span class="compact-label" aria-hidden="true">考勤</span>
              <ul v-if="row.attendance.length" class="progress-meetings">
                <li v-for="(meeting, index) in row.attendance" :key="index">
                  <span>{{ meeting.label }}</span><LabState :state="meeting.status" />
                </li>
              </ul>
              <span v-else class="lab-meta">暂无课次</span>
            </td>
            <td class="progress-quiz" role="cell">
              <span class="compact-label" aria-hidden="true">小测</span>
              <span>{{ row.quiz_status }}<template v-if="row.quiz_score !== null"> · {{ row.quiz_score }} 分</template></span>
            </td>
            <td class="progress-report" role="cell">
              <span class="compact-label" aria-hidden="true">报告</span>
              <LabState :state="row.state" />
            </td>
            <td class="progress-score" role="cell">
              <span class="compact-label" aria-hidden="true">已公布成绩</span>
              <span>{{ row.score ?? '—' }}<small v-if="row.score !== null" class="compact-unit"> 分</small></span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.task-progress { container-type: inline-size; min-width: 0; }
.progress-table { font-variant-numeric: tabular-nums; }
.progress-table tbody tr:last-child > * { border-bottom: 0; }
.progress-table .progress-student { position: static; background: transparent; white-space: normal; overflow-wrap: anywhere; }
.progress-student small { display: block; color: var(--muted); font-size: 12px; font-weight: 400; }
.progress-quiz, .progress-score { white-space: nowrap; }
.progress-meetings { display: grid; gap: 6px; padding: 0; margin: 0; list-style: none; }
.progress-meetings li { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; }
.compact-label, .compact-unit { display: none; }

@container (max-width: 560px) {
  .progress-wrap { max-height: none; border: 0; background: transparent; overflow: visible; }
  .progress-table { display: block; }
  .progress-table thead {
    position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%);
  }
  .progress-table tbody { display: grid; gap: 10px; }
  .progress-table tbody tr {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(92px, 1fr);
    grid-template-areas: 'student score' 'quiz report' 'attendance attendance';
    gap: 12px 14px;
    padding: 13px;
    border: 1px solid var(--line);
    border-radius: var(--workspace-radius);
    background: var(--paper);
  }
  .progress-table tbody :is(th, td) { min-width: 0; padding: 0; border: 0; }
  .progress-student { grid-area: student; align-self: center; }
  .progress-score { grid-area: score; text-align: right; color: var(--navy); font-weight: 650; }
  .progress-score > span:last-child { font-size: 18px; }
  .progress-quiz { grid-area: quiz; align-self: start; white-space: normal; }
  .progress-report { grid-area: report; align-self: start; }
  .progress-table .progress-attendance { grid-area: attendance; border-top: 1px solid var(--line); padding-top: 10px; }
  .compact-label { display: block; color: var(--muted); margin-bottom: 3px; font-size: 12px; font-weight: 500; }
  .compact-unit { display: inline; font-size: 12px; font-weight: 500; }
  .progress-meetings li {
    display: grid; grid-template-columns: minmax(0, 1fr) max-content; gap: 8px;
  }
}
</style>
