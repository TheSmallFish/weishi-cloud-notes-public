<script setup>
defineProps({ question: { type: Object, required: true }, group: { type: String, required: true } })

const MIN_OPTIONS = 2
const MAX_OPTIONS = 8

function removeLast(question) {
  question.options.pop()
  question.correct = Math.min(question.correct, question.options.length - 1)
}
</script>

<template>
  <label>题干<textarea v-model="question.prompt" rows="2" required></textarea></label>
  <div v-for="(_, index) in question.options" :key="index" class="form-line">
    <label>选项 {{ index + 1 }}<input v-model="question.options[index]" required></label>
    <label class="lab-check"><input v-model="question.correct" type="radio" :name="group" :value="index">正确答案</label>
  </div>
  <div class="controls">
    <button v-if="question.options.length < MAX_OPTIONS" class="quiet" type="button" @click="question.options.push('')">添加选项</button>
    <button v-if="question.options.length > MIN_OPTIONS" class="quiet" type="button" @click="removeLast(question)">移除末项</button>
  </div>
  <label>分值<input v-model.number="question.points" type="number" min="0.01" step="any" required></label>
  <label>解析<textarea v-model="question.explanation" rows="2"></textarea></label>
</template>
