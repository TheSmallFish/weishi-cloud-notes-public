<script setup>
import { ChevronLeft, ChevronRight } from 'lucide-vue-next'
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({ items: Array, active: String, label: String, disabled: Boolean })
defineEmits(['select'])
const bar = ref(null)
const overflow = ref(false)
const moreRight = ref(false)
let observer

function updateScroll() {
  if (!bar.value) return
  const { scrollWidth, clientWidth, scrollLeft } = bar.value
  overflow.value = scrollWidth - clientWidth > 2
  moreRight.value = scrollWidth - clientWidth - scrollLeft > 2
}

function move() {
  const target = bar.value
  const smooth = !window.matchMedia('(prefers-reduced-motion: reduce)').matches
  target.scrollBy({ left: (moreRight.value ? 1 : -1) * target.clientWidth, behavior: smooth ? 'smooth' : 'auto' })
}

watch(() => [props.active, props.items.length], async () => {
  await nextTick()
  const target = bar.value
  const selected = target?.querySelector('[aria-current="page"]')
  if (selected) {
    const bounds = target.getBoundingClientRect()
    const button = selected.getBoundingClientRect()
    if (button.left < bounds.left || button.right > bounds.right) target.scrollLeft += button.left - bounds.left
  }
  updateScroll()
}, { immediate: true, flush: 'post' })

onMounted(() => {
  observer = new ResizeObserver(updateScroll)
  observer.observe(bar.value)
  updateScroll()
})
onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <div class="section-tab-rail">
    <nav ref="bar" class="workspace-sections" :aria-label="label" @scroll.passive="updateScroll">
      <button v-for="item in items" :key="item.id" type="button" :disabled="disabled"
        :aria-current="active === item.id ? 'page' : undefined" @click="$emit('select', item.id)">
        <component v-if="item.icon" :is="item.icon" :size="16" aria-hidden="true" />{{ item.label }}
      </button>
    </nav>
    <button v-if="overflow" type="button" class="quiet section-tab-hint" :disabled="disabled"
      :aria-label="label + (moreRight ? '，查看更多' : '，查看前面的项目')" @click="move">
      <ChevronLeft v-if="!moreRight" :size="15" aria-hidden="true" />
      <span>{{ moreRight ? '横向滑动查看更多' : '滑回前面的项目' }}</span>
      <ChevronRight v-if="moreRight" :size="15" aria-hidden="true" />
    </button>
  </div>
</template>

<style scoped>
.section-tab-rail { min-width: 0; }
.section-tab-hint { display: flex; gap: 4px; align-items: center; margin-left: auto; min-height: 28px; }
</style>
