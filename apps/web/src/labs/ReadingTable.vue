<script setup>
import { ref } from 'vue'
import { Trash2 } from 'lucide-vue-next'

defineProps({
  fields: { type: Array, required: true },
  rows: { type: Array, required: true },
  label: { type: String, default: '原始读数表' },
  editable: Boolean,
})
defineEmits(['remove'])

const region = ref(null)
function focusLast() {
  const input = region.value?.querySelector('tbody tr:last-child input')
  input?.focus({ preventScroll: true })
  input?.scrollIntoView({ block: 'nearest', inline: 'nearest' })
}
defineExpose({ focusLast })
</script>

<template>
  <div ref="region" class="readings lab-table-wrap scroll-region" role="region" tabindex="0" :aria-label="label">
    <table class="lab-table">
      <thead>
        <tr>
          <th scope="col">序号</th>
          <th v-for="field in fields" :key="field.key" scope="col">{{ field.label }} {{ field.unit }}</th>
          <th scope="col">备注</th>
          <th v-if="editable" scope="col">操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(row, index) in rows" :key="index">
          <th scope="row"><span class="compact-label">读数 </span>{{ index + 1 }}</th>
          <td v-for="field in fields" :key="field.key">
            <span class="compact-label" aria-hidden="true">{{ field.label }} {{ field.unit }}</span>
            <slot name="value" :row="row" :field="field">{{ row.values[field.key] ?? '—' }}</slot>
          </td>
          <td>
            <span class="compact-label" aria-hidden="true">备注</span>
            <slot name="note" :row="row">{{ row.note || '—' }}</slot>
          </td>
          <td v-if="editable" class="remove-cell">
            <button type="button" class="quiet danger-text" :aria-label="'移除第 ' + (index + 1) + ' 行'" @click="$emit('remove', index)">
              <Trash2 :size="15" aria-hidden="true" />移除
            </button>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-if="!rows.length" class="lab-note empty">{{ editable ? '点击「新增读数」记录第一组测量值。' : '暂无读数。' }}</p>
  </div>
</template>

<style scoped>
.readings { container-type: inline-size; border-radius: var(--control-radius); font-variant-numeric: tabular-nums; }
.readings table { font-size: 14px; }
.readings thead th { font-weight: 600; }
.readings tbody th { position: static; color: var(--muted); background: transparent; width: 1%; }
.readings tbody :is(th,td) { vertical-align: middle; }
.readings tbody tr:last-child > * { border-bottom: 0; }
.readings tbody tr:focus-within { background: #f6faff; }
.remove-cell { width: 1%; }
.remove-cell button { display: flex; align-items: center; gap: 4px; min-height: 40px; white-space: nowrap; }
.compact-label { display: none; }
.empty { text-align: center; padding: 18px 10px; }
@container (max-width: 580px) {
  .readings table, .readings tbody { display: block; }
  .readings thead { position: absolute; width: 1px; height: 1px; clip-path: inset(50%); overflow: hidden; }
  .readings tr { display: grid; grid-template-columns: 1fr auto; padding: 5px 12px 13px; gap: 6px; }
  .readings tr + tr { border-top: 1px solid var(--line); }
  .readings tbody :is(th, td) { width: auto; padding: 0; border: 0; }
  .readings tbody th { align-self: center; color: var(--accent); }
  .compact-label { display: inline; }
  .readings td:not(.remove-cell) {
    display: grid; grid-column: 1 / -1; grid-template-columns: minmax(0, 38%) minmax(0, 1fr);
    gap: 10px; align-items: center; overflow-wrap: anywhere;
  }
  td .compact-label { color: var(--muted); font-size: 13px; }
  .readings td :slotted(input) { min-width: 0; margin: 0; }
  .remove-cell { grid-area: 1 / 2; }
}
</style>
