<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({ items: Array, active: String, label: String, disabled: Boolean })
defineEmits(['select'])
const bar = ref(null)
const scrollTolerance = 2
const moreLeft = ref(false)
const moreRight = ref(false)
let observer

function updateScroll() {
  if (!bar.value) return
  const { scrollWidth, clientWidth, scrollLeft } = bar.value
  moreLeft.value = scrollLeft > scrollTolerance
  moreRight.value = scrollWidth - clientWidth - scrollLeft > scrollTolerance
}

function revealActive() {
  const target = bar.value
  const selected = target?.querySelector('[aria-current="page"]')
  if (selected) {
    const bounds = target.getBoundingClientRect()
    const button = selected.getBoundingClientRect()
    if (button.left < bounds.left || button.right > bounds.right) target.scrollLeft += button.left - bounds.left
  }
  updateScroll()
}

watch(() => [props.active, props.items], revealActive, { flush: 'post' })

onMounted(() => {
  observer = new ResizeObserver(updateScroll)
  observer.observe(bar.value)
  revealActive()
})
onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <div class="section-tab-rail" :class="{ 'section-tab-rail--left': moreLeft, 'section-tab-rail--right': moreRight }">
    <nav ref="bar" class="workspace-sections" :aria-label="label" @scroll.passive="updateScroll">
      <button v-for="item in items" :key="item.id" type="button" :disabled="disabled"
        :aria-current="active === item.id ? 'page' : undefined" @click="$emit('select', item.id)">
        <component v-if="item.icon" :is="item.icon" :size="16" aria-hidden="true" />{{ item.label }}
      </button>
    </nav>
  </div>
</template>

<style scoped>
.section-tab-rail { --section-tab-fill: #eaf0f9; position: relative; min-width: 0; }
.section-tab-rail--left::before,
.section-tab-rail--right::after {
  content: '';
  position: absolute;
  z-index: 1;
  inset-block: 4px;
  width: 22px;
  pointer-events: none;
}
.section-tab-rail--left::before {
  left: 0;
  border-radius: 8px 0 0 8px;
  background: linear-gradient(to right, var(--line), transparent);
}
.section-tab-rail--right::after {
  right: 0;
  border-radius: 0 8px 8px 0;
  background: linear-gradient(to left, var(--line), transparent);
}
</style>
