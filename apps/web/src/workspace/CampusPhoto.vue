<script setup>
import { computed } from 'vue'
import architecture from '../assets/campus-architecture.webp'
import yanLake from '../assets/campus-yan-lake.webp'

import minggugong from '../assets/campus-minggugong.webp'

const scenes = { student: yanLake, teacher: architecture, admin: minggugong }
const props = defineProps({ scene: { type: String, required: true } })
const sceneImage = computed(() => scenes[props.scene])
</script>

<template>
  <figure class="campus-photo campus-photo--banner" :data-scene="scene">
    <img :src="sceneImage" alt="" decoding="async">
    <div v-if="$slots.default" class="campus-photo__content"><slot /></div>
  </figure>
</template>
