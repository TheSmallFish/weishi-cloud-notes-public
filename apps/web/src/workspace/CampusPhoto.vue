<script setup>
import { computed } from 'vue'
import architecture from '../assets/campus-architecture.webp'
import entrance from '../assets/campus-entrance.webp'
import courtyard from '../assets/campus-courtyard.webp'

const scenes = { auth: entrance, student: courtyard, teacher: architecture }
const props = defineProps({ scene: { type: String, required: true } })
const sceneImage = computed(() => scenes[props.scene])
</script>

<template>
  <figure class="campus-photo" :class="scene === 'auth' ? 'campus-photo--auth' : 'campus-photo--banner'" :data-scene="scene">
    <img :src="sceneImage" alt="" decoding="async">
    <div v-if="$slots.default" class="campus-photo__content"><slot /></div>
  </figure>
</template>
