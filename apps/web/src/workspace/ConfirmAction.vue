<script setup>
import { nextTick, ref } from 'vue'

defineProps({ label: String, message: String, busy: Boolean, confirmLabel: { type: String, default: '确认删除' } })
const emit = defineEmits(['confirm'])
const expanded = ref(false)
const trigger = ref(null)
const cancel = ref(null)

async function toggle(value) {
  expanded.value = value
  await nextTick()
  const target = value ? cancel.value : trigger.value
  target?.focus()
}
</script>

<template>
  <div class="confirm-action">
    <button v-if="!expanded" ref="trigger" class="quiet danger-text" type="button" :disabled="busy"
      @click="toggle(true)">{{ label }}</button>
    <div v-else class="confirm-action__panel" role="group" :aria-label="label" @keydown.esc.stop="toggle(false)">
      <p>{{ message }}</p>
      <div class="controls">
        <button ref="cancel" class="secondary" type="button" :disabled="busy" @click="toggle(false)">取消</button>
        <button class="secondary danger" type="button" :disabled="busy" @click="emit('confirm')">{{ confirmLabel }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.confirm-action { max-width: 100%; }
.confirm-action__panel { padding: 10px 12px; background: #fff2f0; border: 1px solid #eed0cb; border-radius: 8px; }
.confirm-action__panel p { margin-bottom: 8px; color: #742629; overflow-wrap: anywhere; }
.confirm-action__panel .controls { margin-top: 0; }
</style>
