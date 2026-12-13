<script>
const images = 'image/jpeg,image/png,image/webp'
export const fileTypes = {
  images,
  documents: 'application/pdf,' + images,
  spreadsheet: '.csv,.xlsx',
  pdf: '.pdf,application/pdf',
}
</script>

<script setup>
import { Camera, FileUp } from 'lucide-vue-next'

const props = defineProps({
  label: { type: String, required: true },
  accept: { type: String, required: true },
  capture: String,
  disabled: Boolean,
  required: Boolean,
  file: File,
})
const emit = defineEmits(['select'])

function select(event) {
  const input = event.target
  const file = input.files[0]
  // Forms with native required validation must retain the selection until submission.
  if (!props.required) input.value = ''
  if (file || props.required) emit('select', file ?? null)
}
</script>

<template>
  <label class="file-picker" :class="{ 'file-picker--disabled': disabled }">
    <span class="file-picker__button">
      <component :is="capture ? Camera : FileUp" :size="18" aria-hidden="true" />
      {{ label }}
    </span>
    <span v-if="file" class="lab-note">{{ file.name }}</span>
    <input type="file" :aria-label="label" :accept="accept" :capture="capture"
      :disabled="disabled" :required="required" @change="select">
  </label>
</template>

<style scoped>
label.file-picker {
  display: inline-flex; position: relative; align-items: center; gap: 8px; flex-wrap: wrap;
  min-width: 0; max-width: 100%; margin: 0; overflow-wrap: anywhere; cursor: pointer;
}
.file-picker__button {
  display: inline-flex; align-items: center; justify-content: center; gap: 7px;
  color: var(--accent); background: var(--sky); min-height: 44px; padding: 8px 14px;
  border-radius: var(--control-radius); font-size: 14px; font-weight: 600;
}
.file-picker input[type="file"] {
  position: absolute; inset: 0; width: 100%; height: 100%; min-height: 0;
  opacity: 0; cursor: pointer; margin: 0; padding: 0;
}
.file-picker:focus-within .file-picker__button { outline: 2px solid var(--accent); outline-offset: 2px; }
.file-picker:hover .file-picker__button { background: #dceaff; }
.file-picker--disabled { opacity: .6; }
</style>
