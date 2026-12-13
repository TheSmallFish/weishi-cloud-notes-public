<script setup>
import { stateLabels } from './labApi.js'

defineProps({ state: { type: String, required: true }, prefix: String })
</script>

<template>
  <span class="lab-state status" :data-state="state">{{ prefix }}{{ stateLabels[state] ?? '待确认' }}</span>
</template>

<style scoped>
.status {
  display: inline-flex; align-items: center; gap: 6px; font-size: 12px; font-weight: 600;
  color: var(--accent); white-space: nowrap;
}
.status::before { content: ""; width: 6px; height: 6px; background: currentColor; border-radius: 50%; }
.status:is([data-state="graded"], [data-state="approved"], [data-state="present"], [data-state="published"]) {
  color: #096950; background: #e0f6ee;
}
.status:is([data-state="pending"], [data-state="returned"], [data-state="missing"], [data-state="late"], [data-state="unverified"]) {
  color: #8a4a05; background: #fff1d8;
}
.status:is([data-state="withdrawn"], [data-state="draft"], [data-state="exempt"]) {
  color: var(--muted); background: var(--canvas);
}
.status:is([data-state="rejected"], [data-state="absent"]) {
  color: var(--error-text); background: var(--error-bg);
}
</style>
