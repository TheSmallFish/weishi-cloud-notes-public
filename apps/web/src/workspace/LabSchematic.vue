<script setup>
defineProps({ variant: { type: String, default: 'paper' } })
</script>

<template>
  <div class="lab-schematic" :data-variant="variant" aria-hidden="true">
    <svg viewBox="0 0 120 120" fill="none" stroke="currentColor" stroke-linecap="round">
      <circle cx="60" cy="60" r="54" opacity=".4" />
      <g class="dial-scale">
        <path v-for="tick in 48" :key="tick" :transform="'rotate(' + tick * 7.5 + ' 60 60)'"
          :d="tick % 4 ? 'M60 10v2' : 'M60 9v6'" :opacity="tick % 4 ? .5 : 1" />
      </g>
      <circle cx="60" cy="60" r="41" stroke-opacity=".48" />
      <path d="M33 60h54M60 28v64" stroke-dasharray="1 4" opacity=".35" />
      <path class="solution" d="M42 69Q50 64 59 68T77 68L81 75Q84 82 76 82H44Q36 82 39 75Z" stroke="none" />
      <path d="M50 35h20m-16 0v15L39 75q-3 7 5 7h32q8 0 5-7L66 50V35" stroke-width="2.6" stroke-linejoin="round" />
      <path d="M60 43h5m-5 6h5m-5 6h8" stroke-width="1.6" />
      <path class="trace" d="M1 66H27Q33 66 36 61T42 66Q46 73 50 62T56 65Q60 82 65 66T71 64Q74 70 79 66H119" stroke-width="2" />
    </svg>
  </div>
</template>

<style scoped>
.lab-schematic {
  --signal: #007d86;
  color: #2363ad; inline-size: clamp(76px, 10vw, 104px); aspect-ratio: 1;
}
.lab-schematic[data-variant="cover"] {
  --signal: #83fff0;
  color: white; inline-size: clamp(82px, 10vw, 134px);
  border-radius: 50%; background: radial-gradient(circle, #08294dcb 44%, #0e2e4f70 63%, transparent 65%);
}
.lab-schematic svg { display: block; width: 100%; }
.solution { fill: var(--signal); opacity: .25; }
.trace { stroke: var(--signal); }
@media (prefers-reduced-motion: no-preference) {
  .trace { stroke-dasharray: 180; animation: lab-trace .9s ease-out; }
  @keyframes lab-trace { from { stroke-dashoffset: 180; } to { stroke-dashoffset: 0; } }
}
</style>
