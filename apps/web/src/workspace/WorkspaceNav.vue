<script setup>
import { computed } from 'vue'
import { Bell, BookOpen, Database, FlaskConical, LayoutDashboard, UserRound, Users } from 'lucide-vue-next'

const props = defineProps({ role: String, active: String })
const emit = defineEmits(['navigate'])
const items = computed(() => props.role === 'admin' ? [
  { id: 'dashboard', name: '工作台', icon: LayoutDashboard },
  { id: 'people', name: '人员管理', icon: Users },
  { id: 'admin-lab', name: '导入与模板', icon: Database },
  { id: 'account', name: '我的账号', icon: UserRound },
] : [
  { id: 'dashboard', name: '工作台', icon: LayoutDashboard },
  { id: 'courses', name: props.role === 'teacher' ? '教学课程' : '我的课程', icon: BookOpen, related: 'lab' },
  { id: 'notices', name: '消息', icon: Bell },
  { id: 'account', name: '我的账号', icon: UserRound },
])
</script>

<template>
  <aside class="shell-nav">
    <div class="shell-brand">
      <span class="shell-brand__mark"><FlaskConical :size="21" aria-hidden="true" /></span>
      <div><strong>唯实云记</strong><small>南航实验课程</small></div>
    </div>
    <nav class="shell-tabs" aria-label="工作区导航">
      <button v-for="item in items" :key="item.id" type="button"
        :aria-current="active === item.id || active === item.related ? 'page' : undefined"
        @click="emit('navigate', item.id)">
        <component :is="item.icon" :size="19" aria-hidden="true" /><span>{{ item.name }}</span>
      </button>
    </nav>
  </aside>
</template>
