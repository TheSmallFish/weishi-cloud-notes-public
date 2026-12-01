<script setup>
defineProps({ page: Number, total: Number, next: Boolean, busy: Boolean, label: String })
defineEmits(['previous', 'next'])
</script>

<template>
  <nav class="compact-pager" :aria-label="label || '分页'">
    <button type="button" class="secondary" :disabled="busy || page <= 1" @click="$emit('previous')">上一页</button>
    <span aria-live="polite">第 {{ page }} 页<template v-if="total"> / 共 {{ total }} 页</template></span>
    <button type="button" class="secondary" :disabled="busy || !next" @click="$emit('next')">下一页</button>
  </nav>
</template>
