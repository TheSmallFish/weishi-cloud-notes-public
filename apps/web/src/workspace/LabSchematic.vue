<script setup>
import { FlaskConical } from 'lucide-vue-next'

defineProps({ variant: { type: String, default: 'paper' } })
</script>

<template>
  <div class="lab-schematic" :data-variant="variant" aria-hidden="true">
    <div class="lab-schematic__dial"><FlaskConical :size="36" :stroke-width="1.4" /></div>
    <span class="lab-schematic__beam"></span>
  </div>
</template>

<style scoped>
.lab-schematic {
  display: grid;
  place-items: center;
  position: relative;
  overflow: hidden;
  inline-size: clamp(4.5rem, 15vw, 10rem);
  block-size: 5.75rem;
  color: #2860a5;
  background: linear-gradient(90deg, transparent 49%, #3973bb2b 50%, transparent 51%),
    linear-gradient(0deg, transparent 49%, #3973bb2b 50%, transparent 51%);
  background-size: 14px 14px;
  border-radius: 12px;
}
.lab-schematic__dial {
  display: grid;
  place-items: center;
  inline-size: 4.375rem;
  aspect-ratio: 1;
  border: 1px solid currentColor;
  outline: 1px dashed currentColor;
  outline-offset: 5px;
  border-radius: 50%;
}
.lab-schematic__beam {
  position: absolute;
  inset-inline: 0;
  height: 1px;
  background: linear-gradient(90deg, transparent, currentColor, transparent);
  opacity: 0;
  animation: lab-readout 1.4s ease-out 1;
}
.lab-schematic[data-variant="cover"] {
  color: #d9efff;
  background: #112e53ac;
  inline-size: clamp(4.75rem, 13vw, 9rem);
  block-size: clamp(4.75rem, 12vw, 8rem);
}
@keyframes lab-readout {
  0% { transform: translateY(-38px); opacity: 0; }
  35% { opacity: .78; }
  100% { transform: translateY(38px); opacity: 0; }
}
@media (max-width: 520px) {
  .lab-schematic__dial { inline-size: 3rem; }
  .lab-schematic__dial svg { width: 1.55rem; height: 1.55rem; }
}
@media (prefers-reduced-motion: reduce) {
  .lab-schematic__beam { animation: none; }
}
</style>
