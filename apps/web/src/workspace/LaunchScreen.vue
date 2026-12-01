<script setup>
import { onBeforeUnmount, onMounted } from 'vue'

const emit = defineEmits(['finished'])
const DURATION_MS = 2000
let timer

onMounted(() => { timer = setTimeout(() => emit('finished'), DURATION_MS) })
onBeforeUnmount(() => clearTimeout(timer))
</script>

<template>
  <main class="launch" aria-label="唯实云记正在启动">
    <div class="launch__identity">
      <img src="/assets/weishi-icon.png" width="112" height="112" alt="">
      <h1>唯实云记</h1>
      <p>实验记录与数据管理</p>
    </div>
  </main>
</template>

<style scoped>
.launch {
  display: grid; place-items: center; min-height: 100dvh; padding: 28px;
  background:
    radial-gradient(ellipse at 50% 44%, #204d7500 19%, #0c2346db 61%),
    repeating-linear-gradient(0deg, #76dcf31c 0 1px, transparent 1px 29px),
    repeating-linear-gradient(90deg, #76dcf31c 0 1px, transparent 1px 29px),
    radial-gradient(ellipse at 50% 38%, #234f76, #0b2344 68%);
  color: #f6fbff; text-align: center;
}
.launch__identity img {
  width: clamp(82px, 15vw, 112px); height: auto; border-radius: 24px; border: 1px solid #78dcf1aa;
  box-shadow: 0 12px 45px #03132992;
}
.launch h1 { margin: 15px 0 5px; font-size: clamp(31px, 6vw, 46px); font-weight: 750; letter-spacing: .13em; }
.launch p { color: #87dfee; letter-spacing: .11em; }
@media (prefers-reduced-motion: no-preference) {
  .launch__identity { animation: launch-in 350ms ease-out both; }
}
@keyframes launch-in { from { opacity: .55; transform: translateY(8px); } }
</style>
