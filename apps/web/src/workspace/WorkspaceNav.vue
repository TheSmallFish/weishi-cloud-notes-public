<script setup>
import { computed } from 'vue'
import { Bell, BookOpen, Database, LayoutDashboard, UserRound, Users } from 'lucide-vue-next'
import WorkspaceBrand from './WorkspaceBrand.vue'

const props = defineProps({ role: String, active: String })
const emit = defineEmits(['navigate'])
const dashboard = { id: 'dashboard', name: '工作台', icon: LayoutDashboard }
const account = { id: 'account', name: '我的账号', compact: '我的', icon: UserRound }
const staffPages = [
  { id: 'people', name: '人员管理', icon: Users },
  { id: 'admin-lab', name: '导入与模板', icon: Database },
]
const items = computed(() => [
  dashboard,
  ...(props.role === 'admin' ? staffPages : [
    { id: 'courses', name: props.role === 'teacher' ? '教学课程' : '我的课程', compact: '课程', icon: BookOpen },
    { id: 'notices', name: '消息', icon: Bell },
  ]),
  account,
])
</script>

<template>
  <aside class="shell-nav">
    <WorkspaceBrand />
    <nav class="shell-tabs" aria-label="工作区导航">
      <button v-for="item in items" :key="item.id" type="button" :aria-label="item.name" :title="item.name"
        :aria-current="active === item.id ? 'page' : undefined" @click="emit('navigate', item.id)">
        <component :is="item.icon" :size="19" aria-hidden="true" />
        <span class="shell-tabs__label">{{ item.name }}</span>
        <span class="shell-tabs__compact">{{ item.compact || item.name }}</span>
      </button>
    </nav>
  </aside>
</template>
