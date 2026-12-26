<script setup>
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { courses } from '../api/courses.js'
import PageControls from '../workspace/PageControls.vue'

const props = defineProps({
  role: { type: String, required: true },
  section: { type: String, required: true },
  label: String,
  query: { type: String, default: '' },
  active: { type: Boolean, default: true },
  revision: { type: Number, default: 0 },
  disabled: Boolean,
})
const emit = defineEmits(['expired'])
const result = ref(null)
const loading = ref(false)
const failed = ref(false)
const page = ref(1)
const grid = ref(null)
const pageSize = ref(0)
const MIN_COURSES_PER_PAGE = 6
const MIN_GRID_ROWS = 2
const SEARCH_DELAY_MS = 250
let generation = 0
let timer
let observer

function fitPageToGrid() {
  if (!grid.value.clientWidth) return
  const columns = getComputedStyle(grid.value).gridTemplateColumns.trim().split(/\s+/).length
  const rows = Math.max(MIN_GRID_ROWS, Math.ceil(MIN_COURSES_PER_PAGE / columns))
  pageSize.value = columns * rows
}

function load(number, delay = 0) {
  clearTimeout(timer)
  const requestId = ++generation
  page.value = number
  failed.value = false
  loading.value = props.active
  if (!props.active) return
  timer = setTimeout(async () => {
    try {
      const data = await courses.page(props.role, props.section, props.query.trim(), number, pageSize.value)
      if (requestId !== generation) return
      result.value = data
      page.value = data.page
    } catch (error) {
      if (requestId !== generation) return
      if (error.code === 'SESSION_EXPIRED') emit('expired')
      else failed.value = true
    } finally {
      if (requestId === generation) loading.value = false
    }
  }, delay)
}

watch(() => ({
  role: props.role, section: props.section, query: props.query,
  active: props.active, revision: props.revision, pageSize: pageSize.value,
}), (current, previous) => {
  if (!current.pageSize) return
  const queryChanged = previous && current.query !== previous.query
  const reset = !previous?.pageSize || queryChanged || current.role !== previous.role || current.section !== previous.section
  if (reset) result.value = null
  const first = reset ? 0 : (page.value - 1) * previous.pageSize
  load(Math.floor(first / current.pageSize) + 1, queryChanged && current.query ? SEARCH_DELAY_MS : 0)
}, { immediate: true })
onMounted(() => {
  fitPageToGrid()
  observer = new ResizeObserver(fitPageToGrid)
  observer.observe(grid.value)
})
onUnmounted(() => {
  generation++
  clearTimeout(timer)
  observer?.disconnect()
})
</script>

<template>
  <div class="list-window" :aria-busy="loading">
    <div v-if="failed" class="controls">
      <span role="alert">课程加载失败。</span>
      <button type="button" class="secondary" @click="load(page)">重试</button>
    </div>
    <template v-else-if="result">
      <PageControls v-if="result.pages > 1" :label="label" :page="result.page" :total="result.pages"
        :next="result.page < result.pages" :busy="loading || disabled"
        @previous="load(result.page - 1)" @next="load(result.page + 1)" />
      <slot v-if="!result.items.length" name="empty" />
    </template>
    <span v-else-if="loading" class="lab-note" role="status">正在加载课程…</span>
    <div ref="grid" class="course-grid">
      <slot v-if="result && !failed" :rows="result.items" :loading="loading" />
    </div>
  </div>
</template>

<style scoped>
.course-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(285px, 100%), 1fr));
  gap: 14px;
}
</style>
