<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ChevronLeft, ChevronRight } from 'lucide-vue-next'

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

// Reserve the faded edges only on sides that have more content.
function reveal(button) {
  const nav = bar.value
  if (!nav || !button) return
  const bounds = nav.getBoundingClientRect()
  const item = button.getBoundingClientRect()
  const inset = parseFloat(getComputedStyle(nav).scrollPaddingLeft) || 0
  const left = bounds.left + (nav.scrollLeft > scrollTolerance ? inset : 0)
  const right = bounds.right - (nav.scrollWidth - nav.clientWidth - nav.scrollLeft > scrollTolerance ? inset : 0)
  if (item.left < left) nav.scrollLeft -= left - item.left
  else if (item.right > right) nav.scrollLeft += item.right - right
}

function onTabFocus(event) {
  if (event.currentTarget.matches(':focus-visible')) reveal(event.currentTarget)
}

function revealActive() {
  reveal(bar.value?.querySelector('[aria-current="page"]'))
  updateScroll()
}

function move(direction) {
  const nav = bar.value
  const step = nav.clientWidth - 2 * parseFloat(getComputedStyle(nav).scrollPaddingLeft)
  nav.scrollBy({
    left: direction * Math.max(1, step),
    behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
  })
}

watch(() => [props.active, props.items], revealActive, { flush: 'post' })

onMounted(() => {
  observer = new ResizeObserver(revealActive)
  observer.observe(bar.value)
  revealActive()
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
        :aria-current="active === item.id ? 'page' : undefined" @focus="onTabFocus" @click="$emit('select', item.id)">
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
}
.workspace-sections { scroll-padding-inline: var(--tab-arrow-width); }
.tab-arrow {
  position: absolute;
  z-index: 1;
  inset-block: 2px;
  width: var(--tab-arrow-width);
  padding: 0;
  display: grid;
  place-items: center;
  border: 0;
  border-radius: 9px;
  color: var(--accent);
  background: linear-gradient(var(--fade-direction), var(--section-tab-fill) 55%, transparent);
}
.tab-arrow--left { left: 0; --fade-direction: to right; }
.tab-arrow--right { right: 0; --fade-direction: to left; }
.tab-arrow:focus-visible { outline: 2px solid var(--accent); outline-offset: -2px; }
</style>
