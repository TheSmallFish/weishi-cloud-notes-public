<script setup>
import { useId } from 'vue'
import { ChevronRight } from 'lucide-vue-next'
import LabState from './LabState.vue'

defineProps({ title: String, state: String, action: String })
defineEmits(['open'])
const titleId = useId()
</script>

<template>
  <article class="lab-card lab-entry">
    <div>
      <div class="lab-head">
        <h3 :id="titleId">{{ title }}</h3>
        <LabState v-if="state" :state="state" />
        <slot name="badge" />
      </div>
      <slot />
    </div>
    <button type="button" class="quiet" :aria-describedby="titleId" @click="$emit('open')">
      <span>{{ action }}</span><ChevronRight :size="18" aria-hidden="true" />
    </button>
  </article>
</template>

<style scoped>
.lab-entry {
  position: relative; display: grid; grid-template-columns: minmax(0, 1fr) auto;
  gap: 8px; align-items: center; padding: 16px; box-shadow: var(--workspace-shadow);
}
.lab-entry .lab-head { justify-content: start; gap: 6px 10px; }
.lab-entry :slotted(.lab-meta), .lab-entry button { display: flex; gap: 6px; align-items: center; }
.lab-entry :slotted(.lab-meta) { margin-top: 5px; font-size: 13px; }
.lab-entry :deep(svg) { flex-shrink: 0; }
.lab-entry button { min-height: 44px; }
.lab-entry button::after { content: ""; position: absolute; inset: 0; border-radius: var(--workspace-radius); }
.lab-entry:has(button:focus-visible) { outline: 2px solid var(--accent); }
.lab-entry button:focus-visible { outline: 0; }
.lab-entry:hover { border-color: #a6c2ed; }
@media (max-width: 640px) {
  .lab-entry { padding: 13px; gap: 3px; }
  .lab-entry button span { position: absolute; clip-path: inset(50%); white-space: nowrap; width: 1px; overflow: hidden; }
}
</style>
