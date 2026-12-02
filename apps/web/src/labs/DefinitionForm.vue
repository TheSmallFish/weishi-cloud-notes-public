<script setup>
import { computed, ref } from 'vue'
import { dateField, iso } from './labApi.js'

const props = defineProps({
  initial: { type: Object, default: null }, template: Boolean, members: { type: Array, default: () => [] },
  busy: Boolean, templates: { type: Array, default: () => [] },
})
const emit = defineEmits(['save', 'cancel'])

const groups = [
  { name: 'fields', label: '实验读数', hint: '变量名称与单位由教师维护', prefix: 'value' },
  { name: 'sections', label: '报告栏目', hint: '指定学生需要填写的栏目', prefix: 'section' },
  { name: 'rubric', label: '评分细则', hint: '设置分项名称及满分', prefix: 'score' },
]
const emptyDefinition = () => ({ fields: [], steps: [], sections: [], rubric: [], require_record: false })
const clone = (value) => JSON.parse(JSON.stringify(value))
const definition = ref(clone(props.initial?.definition ?? emptyDefinition()))
const title = ref(props.initial?.title ?? '')
const detail = ref(props.initial?.detail ?? '')
const due = ref(dateField(props.initial?.due_at))
const selected = ref([...(props.initial?.students ?? [])])
const limited = ref(props.initial?.students != null)
const preview = ref(false)
const missingReadings = computed(() => definition.value.require_record && !definition.value.fields.length)
const enabledMembers = computed(() => props.members.filter((person) => person.active && person.account_enabled !== false))

function loadTemplate(event) {
  const selectedTemplate = props.templates.find((item) => item.id === Number(event.target.value))
  if (!selectedTemplate) return
  title.value = selectedTemplate.title
  detail.value = selectedTemplate.detail
  definition.value = clone(selectedTemplate.definition)
}

function add(group) {
  const fields = definition.value[group.name]
  let index = fields.length + 1
  while (fields.some((field) => field.key === group.prefix + index)) index += 1
  const field = { key: group.prefix + index, label: '' }
  if (group.name === 'fields') field.unit = ''
  if (group.name === 'sections') field.required = true
  if (group.name === 'rubric') field.max_score = null
  fields.push(field)
}

function save() {
  if (missingReadings.value) return
  const body = { title: title.value, detail: detail.value, definition: definition.value }
  if (!props.template) {
    body.due_at = iso(due.value)
    body.students = limited.value
      ? enabledMembers.value.filter(person => selected.value.includes(person.id)).map(person => person.id)
      : null
  }
  emit('save', body)
}
</script>

<template>
  <form class="lab-form" @submit.prevent="save">
    <div v-if="templates.length" class="form-line">
      <label>从模板载入<select @change="loadTemplate"><option value="">选择模板</option>
        <option v-for="item in templates" :key="item.id" :value="item.id">{{ item.title }}</option></select></label>
    </div>
    <div class="form-line">
      <label>名称<input v-model="title" required></label>
      <label v-if="!template">提交截止<input v-model="due" type="datetime-local" required></label>
    </div>
    <label>实验说明<textarea v-model="detail" rows="3"></textarea></label>
    <fieldset>
      <legend>实验步骤</legend>
      <div class="scroll-region scroll-list" tabindex="0" aria-label="编辑实验步骤">
        <div v-for="(_, index) in definition.steps" :key="index" class="form-line">
          <label>步骤 {{ index + 1 }}<input v-model="definition.steps[index]" required></label>
          <button class="quiet" type="button" @click="definition.steps.splice(index, 1)">移除</button>
        </div>
      </div>
      <button class="secondary" type="button" @click="definition.steps.push('')">添加步骤</button>
    </fieldset>
    <fieldset v-for="group in groups" :key="group.name">
      <legend>{{ group.label }}</legend>
      <p class="lab-note">{{ group.hint }}</p>
      <div class="scroll-region scroll-list" tabindex="0" aria-label="编辑模板字段">
        <div v-for="(item, index) in definition[group.name]" :key="item.key" class="form-line">
          <label>名称<input v-model="item.label" required></label>
          <label v-if="group.name === 'fields'">单位<input v-model="item.unit"></label>
          <label v-if="group.name === 'rubric'">满分<input v-model.number="item.max_score" type="number" min="0.01" step="any" required></label>
          <label v-if="group.name === 'sections'" class="lab-check"><input v-model="item.required" type="checkbox">必填</label>
          <button class="quiet" type="button" @click="definition[group.name].splice(index, 1)">移除</button>
        </div>
      </div>
      <button class="secondary" type="button" @click="add(group)">添加{{ group.label }}</button>
    </fieldset>
    <label class="lab-check"><input v-model="definition.require_record" type="checkbox"
      :aria-describedby="missingReadings ? 'required-readings-hint' : undefined">报告须引用至少一条实验读数</label>
    <p v-if="missingReadings" id="required-readings-hint" class="lab-note" role="status">请添加至少一个实验读数栏，或取消引用实验读数的要求。</p>
    <label v-if="!template" class="lab-check"><input v-model="limited" type="checkbox">只对选定成员发布</label>
    <div v-if="limited && !template" class="controls">
      <button type="button" class="secondary" :disabled="!enabledMembers.length" @click="selected = enabledMembers.map(person => person.id)">全选在课学生</button>
      <button type="button" class="quiet" :disabled="!selected.length" @click="selected = []">清空选择</button>
      <span class="lab-note">已选 {{ enabledMembers.filter(person => selected.includes(person.id)).length }} / {{ enabledMembers.length }} 人</span>
    </div>
    <div v-if="limited && !template" class="scroll-region lab-chips" tabindex="0" aria-label="实验适用人员">
      <label v-for="person in enabledMembers" :key="person.id" class="lab-check">
        <input v-model="selected" :value="person.id" type="checkbox">{{ person.name }} · {{ person.personnel_id }}
      </label>
    </div>
    <section v-if="preview" class="lab-inset">
      <h3>{{ title || '未填写名称' }}</h3><p class="lab-wrap">{{ detail }}</p>
      <p v-if="definition.fields.length">读数栏 {{ definition.fields.map(field => field.label + (field.unit ? '（' + field.unit + '）' : '')).join('、') }}</p>
      <p v-if="definition.sections.length">报告栏目 {{ definition.sections.map(item => item.label).join('、') }}</p>
      <p v-if="definition.rubric.length">评分项 {{ definition.rubric.map(item => item.label + ' ' + item.max_score).join('、') }}</p>
    </section>
    <div class="controls">
      <button class="primary lab-inline" type="submit" :disabled="busy || missingReadings">{{ template ? '保存模板' : '保存草稿' }}</button>
      <button class="secondary" type="button" @click="preview = !preview">{{ preview ? '收起预览' : '预览' }}</button>
      <button class="quiet" type="button" @click="emit('cancel')">取消</button>
    </div>
  </form>
</template>
