<script setup>
import { ChevronRight } from 'lucide-vue-next'

defineProps({ title: String, subtitle: String, hint: String, arrow: [Object, Function] })
defineEmits(['select'])
</script>

<template>
  <button class="work-item" type="button" @click="$emit('select')">
    <slot name="leading" />
    <span class="work-item__text">
      <strong>{{ title }}</strong>
      <small v-if="subtitle">{{ subtitle }}</small>
    </span>
    <slot name="detail" />
    <component :is="arrow || ChevronRight" :size="16" class="work-item__arrow" aria-hidden="true" />
    <span v-if="hint" class="sr-only">{{ hint }}</span>
  </button>
</template>
