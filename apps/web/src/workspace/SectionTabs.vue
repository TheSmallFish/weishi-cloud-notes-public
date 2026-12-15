<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ChevronLeft, ChevronRight } from 'lucide-vue-next'

const props = defineProps({ items: Array, active: String, label: String, disabled: Boolean })
defineEmits(['select'])
const bar = ref(null)
const moreLeft = ref(false)
const moreRight = ref(false)
let observer
let pageSize = 0
let stride = 0

function firstVisible() {
  return stride ? Math.round(bar.value.scrollLeft / stride) : 0
}

function updateScroll() {
  const first = firstVisible()
  moreLeft.value = first > 0
  moreRight.value = first + pageSize < props.items.length
}

function reveal(button) {
  if (!button || !stride) return
  const index = Array.from(bar.value.children).indexOf(button)
  const first = firstVisible()
  if (index < first) bar.value.scrollLeft = index * stride
  else if (index >= first + pageSize) bar.value.scrollLeft = (index - pageSize + 1) * stride
  updateScroll()
}

function revealActive() {
  reveal(bar.value.querySelector('[aria-current="page"]'))
}

function layout() {
  const nav = bar.value
  // Measure the natural buttons first so wide layouts keep their original spacing.
  nav.classList.remove('paged')
  pageSize = props.items.length
  stride = 0
  if (nav.clientWidth && nav.scrollWidth > nav.clientWidth) {
    const style = getComputedStyle(nav)
    const gap = parseFloat(style.columnGap)
    const widest = Math.max(...Array.from(nav.children, button => button.getBoundingClientRect().width))
    // Keep both arrow slots reserved so reaching an edge never shifts the snap points.
    nav.classList.add('paged')
    const width = nav.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight)
    pageSize = Math.max(1, Math.floor((width + gap) / (widest + gap)))
    stride = (width + gap) / pageSize
    nav.style.setProperty('--tab-size', `${stride - gap}px`)
    revealActive()
  }
  updateScroll()
}

function move(direction) {
  const first = Math.max(0, Math.min(props.items.length - pageSize, firstVisible() + direction * pageSize))
  bar.value.scrollTo({
    left: first * stride,
    behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
  })
}

watch(() => props.items, layout, { flush: 'post' })
watch(() => props.active, revealActive, { flush: 'post' })

onMounted(() => {
  observer = new ResizeObserver(layout)
  observer.observe(bar.value.parentElement)
})
onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <div class="section-tab-rail">
    <button v-if="moreLeft" class="tab-arrow tab-arrow--left" type="button" aria-label="向左查看更多标签" @click="move(-1)">
      <ChevronLeft :size="18" aria-hidden="true" />
    </button>
    <nav ref="bar" class="workspace-sections" :aria-label="label" @scroll.passive="updateScroll">
      <button v-for="item in items" :key="item.id" type="button" :disabled="disabled"
        :aria-current="active === item.id ? 'page' : undefined" @focus="reveal($event.currentTarget)" @click="$emit('select', item.id)">
        <component v-if="item.icon" :is="item.icon" :size="16" aria-hidden="true" />{{ item.label }}
      </button>
    </nav>
    <button v-if="moreRight" class="tab-arrow tab-arrow--right" type="button" aria-label="向右查看更多标签" @click="move(1)">
      <ChevronRight :size="18" aria-hidden="true" />
    </button>
  </div>
</template>

<style scoped>
.section-tab-rail {
  --section-tab-fill: var(--segment-fill);
  --tab-arrow-width: 32px;
  position: relative;
  min-width: 0;
  border-radius: 15px;
  background: var(--section-tab-fill);
}
.workspace-sections.paged {
  margin-inline: var(--tab-arrow-width);
  scroll-snap-type: x mandatory;
  scroll-padding-inline: 4px;
}
.workspace-sections.paged button {
  flex: 0 0 var(--tab-size);
  min-width: 0;
  scroll-snap-align: start;
}
.tab-arrow {
  position: absolute;
  inset-block: 2px;
  width: var(--tab-arrow-width);
  padding: 0;
  display: grid;
  place-items: center;
  border: 0;
  border-radius: 9px;
  color: var(--accent);
  background: transparent;
}
.tab-arrow--left { left: 0; }
.tab-arrow--right { right: 0; }
.tab-arrow:focus-visible { outline-offset: -2px; }
</style>
