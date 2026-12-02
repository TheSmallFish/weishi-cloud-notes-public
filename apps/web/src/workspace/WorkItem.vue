<script setup>
import { ArrowUpRight } from 'lucide-vue-next'
import { deadlineLabel, itemTypes, meetingDate, meetingTime } from './workItems.js'

defineProps({ item: { type: Object, required: true } })
defineEmits(['open'])
</script>

<template>
  <button class="work-item" type="button" @click="$emit('open', item)">
    <span v-if="item.kind === 'meeting'" class="work-item__date">
      <strong>{{ meetingTime(item.at) }}</strong><small>{{ meetingDate(item.at) }}</small>
    </span>
    <span v-else class="work-icon" :data-tone="itemTypes[item.kind].tone">
      <component :is="itemTypes[item.kind].icon" :size="18" aria-hidden="true" />
    </span>
    <span class="work-item__text">
      <strong>{{ item.title }}</strong>
      <small>{{ item.kind === 'meeting' ? item.course : itemTypes[item.kind].label }}<template v-if="item.task_id && item.kind !== 'meeting'"> · {{ item.course }}</template><template v-if="item.place"> · {{ item.place }}</template></small>
    </span>
    <span class="work-item__detail" :class="{ 'work-item__detail--overdue': item.overdue }">
      <template v-if="item.kind === 'meeting'">{{ item.label }}</template>
      <template v-else-if="item.count">{{ item.count }} {{ item.kind === 'review' ? '份待批' : item.kind === 'overdue-return' ? '份逾期' : '条待处理' }}</template>
      <template v-else-if="item.at">{{ item.overdue ? '已截止' : deadlineLabel(item.at) }}</template>
      <template v-else>{{ itemTypes[item.kind].label }}</template>
    </span>
    <ArrowUpRight :size="17" class="work-item__arrow" aria-hidden="true" />
    <span class="sr-only">{{ itemTypes[item.kind].action }}</span>
  </button>
</template>
