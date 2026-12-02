<script setup>
import { computed } from 'vue'
import { ArrowUpRight } from 'lucide-vue-next'
import WorkRow from './WorkRow.vue'
import { deadlineLabel, itemTypes, meetingDate, meetingTime } from './workItems.js'

const props = defineProps({ item: { type: Object, required: true } })
defineEmits(['open'])
const type = computed(() => itemTypes[props.item.kind])
const subtitle = computed(() => {
  const item = props.item
  const parts = [item.kind === 'meeting' ? item.course : type.value.label]
  if (item.task_id && item.kind !== 'meeting') parts.push(item.course)
  if (item.place) parts.push(item.place)
  return parts.join(' · ')
})
</script>

<template>
  <WorkRow :title="item.title" :subtitle="subtitle" :hint="type.action" :arrow="ArrowUpRight" @select="$emit('open', item)">
    <template #leading>
      <span v-if="item.kind === 'meeting'" class="work-item__date">
        <strong>{{ meetingTime(item.at) }}</strong><small>{{ meetingDate(item.at) }}</small>
      </span>
      <span v-else class="work-icon" :data-tone="type.tone">
        <component :is="type.icon" :size="18" aria-hidden="true" />
      </span>
    </template>
    <template #detail>
      <span class="work-item__detail" :class="{ 'work-item__detail--overdue': item.overdue }">
        <template v-if="item.kind === 'meeting'">{{ item.label }}</template>
        <template v-else-if="item.count">{{ item.count }} {{ item.kind === 'review' ? '份待批' : '条待处理' }}</template>
        <template v-else-if="item.at">{{ item.overdue ? '已截止' : deadlineLabel(item.at) }}</template>
        <template v-else>{{ type.label }}</template>
      </span>
    </template>
  </WorkRow>
</template>
