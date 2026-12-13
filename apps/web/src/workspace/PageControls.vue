<script setup>
import { ChevronLeft, ChevronRight } from 'lucide-vue-next'

defineProps({ page: Number, total: Number, next: Boolean, busy: Boolean, label: String })
defineEmits(['previous', 'next'])
</script>

<template>
  <nav class="compact-pager" :aria-label="label || '分页'">
    <button type="button" class="secondary" :disabled="busy || page <= 1" @click="$emit('previous')" aria-label="上一页">
      <ChevronLeft :size="17" aria-hidden="true" /><span>上一页</span>
    </button>
    <span aria-live="polite">第 {{ page }} 页<template v-if="total"> / 共 {{ total }} 页</template></span>
    <button type="button" class="secondary" :disabled="busy || !next" @click="$emit('next')" aria-label="下一页">
      <span>下一页</span><ChevronRight :size="17" aria-hidden="true" />
    </button>
  </nav>
</template>

<style scoped>
.compact-pager {
  display: flex; align-items: center; justify-content: space-between; gap: 6px;
  color: var(--muted); font-size: 13px; font-variant-numeric: tabular-nums;
  container-type: inline-size;
}
.compact-pager button {
  display: inline-flex; align-items: center; justify-content: center; gap: 3px;
  padding: 5px 10px; border-radius: 24px; min-width: 44px; min-height: 40px;
}
.compact-pager button:disabled { background: var(--canvas); color: var(--muted); cursor: default; }
@container (max-width: 330px) {
  .compact-pager button span { display: none; }
}
</style>
