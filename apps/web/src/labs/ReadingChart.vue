<script setup>
import { computed, ref } from 'vue'

const props = defineProps({ fields: Array, rows: Array, exportPath: { type: String, required: true } })
const WIDTH = 560
const HEIGHT = 260
const PAD = 48
const xKey = ref(props.fields[0]?.key)
const yKey = ref(props.fields[1]?.key ?? props.fields[0]?.key)
const type = ref('scatter')
const exportUrl = computed(() => props.exportPath + '?' +
  new URLSearchParams({ x: xKey.value, y: yKey.value, shape: type.value }))
const points = computed(() => {
  const data = props.rows.map(({ values }) => [values[xKey.value], values[yKey.value]])
    .filter(([x, y]) => Number.isFinite(x) && Number.isFinite(y))
  if (!data.length) return []
  const xs = data.map(([x]) => x)
  const ys = data.map(([, y]) => y)
  const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys)
  return data.map(([x, y]) => ({
    x, y, px: PAD + (maxX === minX ? 0.5 : (x - minX) / (maxX - minX)) * (WIDTH - PAD * 2),
    py: HEIGHT - PAD - (maxY === minY ? 0.5 : (y - minY) / (maxY - minY)) * (HEIGHT - PAD * 2),
  }))
})
const axisLabel = (key) => {
  const field = props.fields.find((item) => item.key === key)
  return field?.label + (field?.unit ? ' (' + field.unit + ')' : '')
}
</script>
<template>
  <details v-if="fields.length" class="lab-inset">
    <summary>查看读数图表</summary>
    <div class="form-line">
      <label>横轴<select v-model="xKey"><option v-for="field in fields" :key="field.key" :value="field.key">{{ field.label }}</option></select></label>
      <label>纵轴<select v-model="yKey"><option v-for="field in fields" :key="field.key" :value="field.key">{{ field.label }}</option></select></label>
      <label>图形<select v-model="type"><option value="scatter">散点图</option><option value="line">折线图</option></select></label>
    </div>
    <p v-if="!points.length" class="lab-note">所选列尚无成对读数。</p>
    <template v-else>
      <svg xmlns="http://www.w3.org/2000/svg" :viewBox="'0 0 ' + WIDTH + ' ' + HEIGHT" role="img"
        :aria-label="axisLabel(xKey) + ' 与 ' + axisLabel(yKey) + ' 的读数图'" style="width:100%; max-width:560px; display:block">
        <rect :width="WIDTH" :height="HEIGHT" fill="#fff"/>
        <path :d="'M' + PAD + ' ' + PAD + ' V' + (HEIGHT - PAD) + ' H' + (WIDTH - PAD)" fill="none" stroke="#536984"/>
        <text :x="PAD" :y="PAD - 12" fill="#112a48" font-size="14">{{ axisLabel(yKey) }}</text>
        <text :x="WIDTH - PAD" :y="HEIGHT - 12" text-anchor="end" fill="#112a48" font-size="14">{{ axisLabel(xKey) }}</text>
        <polyline v-if="type === 'line'" :points="points.map(p => p.px + ',' + p.py).join(' ')" fill="none" stroke="#2459ad" stroke-width="2"/>
        <circle v-for="(point, index) in points" :key="index" :cx="point.px" :cy="point.py" r="4" fill="#2459ad">
          <title>{{ point.x }}，{{ point.y }}</title>
        </circle>
        <text :x="PAD" :y="HEIGHT - PAD + 15" font-size="10">{{ Math.min(...points.map(p => p.x)) }}</text>
        <text :x="WIDTH - PAD" :y="HEIGHT - PAD + 15" text-anchor="end" font-size="10">{{ Math.max(...points.map(p => p.x)) }}</text>
        <text :x="PAD - 4" :y="PAD" text-anchor="end" font-size="10">{{ Math.max(...points.map(p => p.y)) }}</text>
      </svg>
      <a class="lab-link" :href="exportUrl">导出已保存图表 SVG</a>
    </template>
  </details>
</template>
