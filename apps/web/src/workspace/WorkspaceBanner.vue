<script setup>
import { ArrowRight, CalendarDays } from 'lucide-vue-next'
import CampusPhoto from './CampusPhoto.vue'
import LabSchematic from './LabSchematic.vue'
import { todayLabel } from './workItems.js'

defineProps({ scene: String, title: String, user: String, action: String })
defineEmits(['action'])
</script>

<template>
  <header class="work-banner">
    <CampusPhoto :scene="scene">
      <div class="work-banner__layout">
        <div class="work-banner__copy">
          <p class="work-banner__date"><CalendarDays :size="16" aria-hidden="true" />{{ todayLabel() }}</p>
          <h1 id="work-title">{{ title }}</h1>
          <p class="work-banner__greeting">{{ user }}，你好</p>
          <button v-if="action" class="work-banner__button" type="button" @click="$emit('action')">
            {{ action }} <ArrowRight :size="16" aria-hidden="true" />
          </button>
        </div>
        <LabSchematic variant="cover" />
      </div>
    </CampusPhoto>
  </header>
</template>
