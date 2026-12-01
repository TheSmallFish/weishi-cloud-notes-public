<script setup>
import { nextTick, ref, watch } from 'vue'

const props = defineProps({ items: Array, active: String, label: String, disabled: Boolean })
defineEmits(['select'])
const bar = ref(null)
watch(() => props.active, async () => {
  await nextTick()
  if (!bar.value || bar.value.scrollWidth <= bar.value.clientWidth) return
  const selected = bar.value.querySelector('[aria-current="page"]')
  if (!selected) return
  const bounds = bar.value.getBoundingClientRect()
  const button = selected.getBoundingClientRect()
  if (button.left < bounds.left || button.right > bounds.right) {
    bar.value.scrollLeft += button.left - bounds.left
  }
}, { immediate: true, flush: 'post' })
</script>

<template>
  <nav ref="bar" class="workspace-sections" :aria-label="label">
    <button v-for="item in items" :key="item.id" type="button" :disabled="disabled" :aria-current="active === item.id ? 'page' : undefined"
      @click="$emit('select', item.id)"><component v-if="item.icon" :is="item.icon" :size="16" aria-hidden="true" />{{ item.label }}</button>
  </nav>
</template>
