<script setup>
import { ChevronRight } from 'lucide-vue-next'

defineProps({ label: String, options: { type: Array, required: true }, selected: String })
defineEmits(['select'])
</script>

<template>
  <div class="work-summary" :class="{ 'work-summary--three': options.length === 3 }" role="group" :aria-label="label">
    <button v-for="option in options" :key="option.label" class="work-stat" type="button"
      :aria-pressed="option.kinds ? selected === option.label : undefined" @click="$emit('select', option)">
      <span class="work-icon" :data-tone="option.tone">
        <component :is="option.icon" :size="18" aria-hidden="true" />
      </span>
      <span><span class="work-stat__label">{{ option.label }}</span><strong>{{ option.number }}</strong></span>
      <ChevronRight class="work-stat__arrow" :size="16" aria-hidden="true" />
    </button>
  </div>
</template>
