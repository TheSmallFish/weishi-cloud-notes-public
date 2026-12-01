<script setup>
import { Check, CircleAlert, X } from 'lucide-vue-next'

defineProps({ message: String, kind: { type: String, default: 'success' } })
defineEmits(['dismiss'])
</script>

<template>
  <div v-if="message" class="feedback-message" :data-kind="kind">
    <component :is="kind === 'error' ? CircleAlert : Check" :size="17" aria-hidden="true" />
    <span :role="kind === 'error' ? 'alert' : 'status'">{{ message }}</span>
    <button class="quiet feedback-message__close" type="button" aria-label="关闭提示" @click="$emit('dismiss')">
      <X :size="18" aria-hidden="true" />
    </button>
  </div>
</template>

<style scoped>
.feedback-message {
  display: flex; align-items: center; gap: 8px; padding: 4px 8px 4px 12px;
  border: 1px solid #c7daf3; border-radius: 9px; background: #eef5ff; color: #18487e;
  font-size: 14px;
}
.feedback-message span { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.feedback-message[data-kind='error'] { border-color: #eed0cb; background: #fff2f0; color: #852627; }
.feedback-message__close { padding: 6px; display: grid; place-items: center; min-height: 34px; min-width: 34px; color: inherit; }
</style>
