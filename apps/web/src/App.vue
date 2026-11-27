<script setup>
import { ref } from 'vue'
import { checkApiHealth } from './api/health.js'

const status = ref('点击按钮检查业务服务。')
const checking = ref(false)

async function checkConnection() {
  checking.value = true
  status.value = '正在检查…'
  try {
    status.value = await checkApiHealth()
      ? '业务服务连接正常。'
      : '业务服务响应异常，请检查服务和地址配置。'
  } catch {
    status.value = '连接失败，请检查服务是否启动。'
  } finally {
    checking.value = false
  }
}
</script>

<template>
  <main class="workspace">
    <section class="panel">
      <h1>唯实云记</h1>
      <h2>服务连通检查</h2>
      <p role="status">{{ status }}</p>
      <button :disabled="checking" @click="checkConnection">检查连接</button>
    </section>
  </main>
</template>

<style>
:root {
  --ink: #132745;
  --accent: #1555a7;
  --canvas: #edf4ff;
  --paper: #ffffff;
  color: var(--ink);
  font-family: "Microsoft YaHei", system-ui, sans-serif;
}

body {
  margin: 0;
  background: var(--canvas);
}

.workspace {
  display: grid;
  min-height: 100dvh;
  place-items: center;
}

.panel {
  box-sizing: border-box;
  width: min(calc(100% - 2rem), 34rem);
  padding: clamp(1.5rem, 5vw, 3rem);
  border-radius: 1rem;
  background: var(--paper);
}

h1 { margin: 0; font-size: 2rem; }
h2 { margin: 1rem 0 0; font-size: 1.15rem; }
p { line-height: 1.6; }

button {
  padding: .7rem 1.2rem;
  border: 0;
  border-radius: .5rem;
  background: var(--accent);
  color: var(--paper);
  font: inherit;
  cursor: pointer;
}

button:focus-visible { outline: 2px solid var(--ink); outline-offset: 3px; }
button:disabled { opacity: .6; cursor: wait; }
</style>
