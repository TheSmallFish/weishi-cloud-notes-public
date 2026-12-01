<script setup>
import { onMounted, ref } from 'vue'
import { ChevronRight, Database, GraduationCap, RotateCw, ShieldCheck, UserRound, Users } from 'lucide-vue-next'
import { roles } from '../accounts/useAccount.js'
import { lab } from '../labs/labApi.js'
import { useLabAction } from '../labs/useLabAction.js'
import WorkspaceBanner from './WorkspaceBanner.vue'

defineProps({ user: String })
const emit = defineEmits(['people', 'imports', 'expired'])
const data = ref(null)
const { busy, error, run } = useLabAction(() => emit('expired'))
const groups = [
  { id: 'student', icon: GraduationCap, tone: 'teal' },
  { id: 'teacher', icon: UserRound },
  { id: 'admin', icon: ShieldCheck, tone: 'indigo' },
]

function load() {
  return run(async () => { data.value = await lab('/dashboard/admin') })
}

onMounted(load)
</script>

<template>
  <section class="work-dashboard" aria-labelledby="work-title" :aria-busy="busy">
    <WorkspaceBanner scene="admin" title="管理工作台" :user="user" action="进入人员管理" @action="emit('people')" />
    <section aria-labelledby="people-summary">
      <div class="work-panel__header">
        <h2 id="people-summary">人员概况</h2>
        <button type="button" class="quiet work-link" aria-label="刷新管理概况" :disabled="busy" @click="load">
          <RotateCw :size="16" aria-hidden="true" />
        </button>
      </div>
      <p v-if="error" class="work-panel work-message" role="alert">{{ error }}</p>
      <p v-else-if="!data" class="work-panel work-message" role="status">正在读取管理概况…</p>
      <div v-if="data" class="admin-summary">
        <button v-for="group in groups" :key="group.id" class="work-stat" type="button" @click="emit('people', group.id)">
          <span class="work-icon" :data-tone="group.tone"><component :is="group.icon" :size="18" aria-hidden="true" /></span>
          <span><span class="work-stat__label">{{ roles[group.id].label }}</span><strong>{{ data.roles[group.id] }}</strong></span>
          <ChevronRight class="work-stat__arrow" :size="16" aria-hidden="true" />
        </button>
      </div>
    </section>
    <div class="work-columns">
      <section class="work-panel" aria-labelledby="admin-pending">
        <div class="work-panel__header"><h2 id="admin-pending"><Database :size="18" aria-hidden="true" />待确认导入</h2></div>
        <button v-if="data?.latest_pending_import_id != null" type="button" class="work-item"
          @click="emit('imports', data.latest_pending_import_id)">
          <span class="work-item__text"><strong>查看最新批次</strong><small>有 {{ data.pending_imports }} 个批次待确认</small></span>
          <ChevronRight class="work-item__arrow" :size="16" aria-hidden="true" />
        </button>
        <p v-else-if="data" class="admin-pending-empty">当前没有待确认批次</p>
      </section>
      <section class="work-panel" aria-labelledby="admin-actions">
        <div class="work-panel__header"><h2 id="admin-actions">管理工具</h2></div>
        <button class="work-item" type="button" @click="emit('people')">
          <span class="work-icon"><Users :size="18" aria-hidden="true" /></span>
          <span class="work-item__text"><strong>人员管理</strong><small>查看和维护师生账号</small></span>
          <ChevronRight class="work-item__arrow" :size="16" aria-hidden="true" />
        </button>
        <button class="work-item" type="button" @click="emit('imports')">
          <span class="work-icon" data-tone="teal"><Database :size="18" aria-hidden="true" /></span>
          <span class="work-item__text"><strong>批量导入与实验模板</strong><small>导入教学数据、维护实验模板</small></span>
          <ChevronRight class="work-item__arrow" :size="16" aria-hidden="true" />
        </button>
      </section>
    </div>
  </section>
</template>

<style scoped>
.admin-summary { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--dashboard-gap); }
.admin-pending-empty { padding: 14px 0; color: var(--muted); font-size: 14px; }
@media (max-width: 640px) {
  .admin-summary { gap: 6px; }
  .admin-summary .work-stat { grid-template-columns: minmax(0, 1fr); justify-items: center; text-align: center; }
  .admin-summary .work-stat__arrow { display: none; }
}
</style>
