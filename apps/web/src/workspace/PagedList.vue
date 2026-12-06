<script>
export const TABLE_PAGE_SIZE = 20
</script>

<script setup>
import { computed, ref, watch } from 'vue'
import PageControls from './PageControls.vue'

const props = defineProps({
  items: { type: Array, required: true },
  size: { type: Number, default: 6 },
  label: String,
  resetKey: [String, Number],
  targetId: Number,
})
const count = computed(() => Math.max(1, Math.ceil(props.items.length / props.size)))
const pageForTarget = () => Math.floor(Math.max(0, props.items.findIndex(item => item.id === props.targetId)) / props.size) + 1
const page = ref(pageForTarget())
const rows = computed(() => props.items.slice((page.value - 1) * props.size, page.value * props.size))
watch(count, total => { page.value = Math.min(page.value, total) })
watch(() => [props.resetKey, props.targetId, props.size], () => { page.value = pageForTarget() })
</script>

<template>
  <div v-if="items.length" class="list-window">
    <PageControls v-if="count > 1" :page="page" :total="count" :next="page < count" :label="label"
      @previous="page -= 1" @next="page += 1" />
    <slot :rows="rows" />
  </div>
</template>
