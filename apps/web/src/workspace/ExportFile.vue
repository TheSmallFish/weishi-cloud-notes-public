<script setup>
import { ref } from 'vue'
import { downloadFile } from '../api/request.js'
import { embeddedWorkspace } from './nativeWorkspace.js'
import { useNotice } from './useNotice.js'
import FeedbackMessage from './FeedbackMessage.vue'

const props = defineProps({ href: String, filename: String, label: String, disabled: Boolean })
const emit = defineEmits(['expired', 'pending'])
const saving = ref(false)
const failed = ref(false)
const { notice, showNotice, clearNotice } = useNotice()

async function save() {
  if (saving.value || props.disabled) return
  clearNotice()
  saving.value = true
  emit('pending', true)
  try {
    await downloadFile(props.href, props.filename)
    failed.value = false
    showNotice('已开始下载，请在浏览器下载列表查看。')
  } catch (error) {
    failed.value = true
    if (error.code === 'SESSION_EXPIRED') emit('expired')
    showNotice(error.code === 'NETWORK_UNAVAILABLE' ? '网络连接中断，请重试。' : '下载失败，请检查登录状态和文件权限。')
  } finally {
    saving.value = false
    emit('pending', false)
  }
}
</script>

<template>
  <!-- HarmonyOS handles progress and the system save dialog through WorkspaceWeb. -->
  <a v-if="embeddedWorkspace && !disabled" class="lab-link" :href="href">{{ label }}</a>
  <button v-else type="button" class="secondary" :disabled="saving || disabled" aria-live="polite" @click="save">
    {{ saving ? '正在准备文件…' : label }}
  </button>
  <FeedbackMessage :message="notice" :kind="failed ? 'error' : 'success'" @dismiss="clearNotice" />
</template>
