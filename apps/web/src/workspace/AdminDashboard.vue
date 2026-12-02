<script setup>
import { computed, onMounted, ref } from 'vue'
import { Database, GraduationCap, RotateCw, ShieldCheck, UserRound, Users } from 'lucide-vue-next'
import { roles } from '../accounts/useAccount.js'
import { lab } from '../labs/labApi.js'
import { useLabAction } from '../labs/useLabAction.js'
import WorkspaceBanner from './WorkspaceBanner.vue'
import WorkspaceSummary from './WorkspaceSummary.vue'
import WorkRow from './WorkRow.vue'

defineProps({ user: String })
const emit = defineEmits(['people', 'imports', 'expired'])
const data = ref(null)
const { busy, error, run } = useLabAction(() => emit('expired'))
const groups = [
  { id: 'student', icon: GraduationCap, tone: 'teal' },
  { id: 'teacher', icon: UserRound },
  { id: 'admin', icon: ShieldCheck, tone: 'indigo' },
]
const totals = computed(() => groups.map(group => ({
  ...group, label: roles[group.id].label, number: data.value?.roles[group.id],
})))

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
      <WorkspaceSummary v-if="data" label="人员概况" :options="totals" @select="emit('people', $event.id)" />
    </section>
    <div class="work-columns">
      <section class="work-panel" aria-labelledby="admin-pending">
        <div class="work-panel__header"><h2 id="admin-pending"><Database :size="18" aria-hidden="true" />待确认导入</h2></div>
        <WorkRow v-if="data?.latest_pending_import_id != null" title="查看最新批次"
          :subtitle="'有 ' + data.pending_imports + ' 个批次待确认'" @select="emit('imports', data.latest_pending_import_id)" />
        <p v-else-if="data" class="admin-pending-empty">当前没有待确认批次</p>
      </section>
      <section class="work-panel" aria-labelledby="admin-actions">
        <div class="work-panel__header"><h2 id="admin-actions">管理工具</h2></div>
        <WorkRow title="人员管理" subtitle="查看和维护师生账号" @select="emit('people')">
          <template #leading><span class="work-icon"><Users :size="18" aria-hidden="true" /></span></template>
        </WorkRow>
        <WorkRow title="批量导入与实验模板" subtitle="导入教学数据、维护实验模板" @select="emit('imports')">
          <template #leading><span class="work-icon" data-tone="teal"><Database :size="18" aria-hidden="true" /></span></template>
        </WorkRow>
      </section>
    </div>
  </section>
</template>

<style scoped>
.admin-pending-empty { padding: 14px 0; color: var(--muted); font-size: 14px; }
</style>
