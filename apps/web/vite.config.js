import { fileURLToPath } from 'node:url'
import vue from '@vitejs/plugin-vue'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ command, mode }) => {
  const plugins = [vue()]
  if (command === 'build' && mode === 'distribution') {
    // Public packages only use photos with explicit redistribution terms.
    const building = fileURLToPath(new URL('./src/assets/campus-architecture.webp', import.meta.url))
    return { plugins, resolve: { alias: [
      { find: '../assets/campus-main.webp', replacement: building },
      { find: '../assets/campus-yan-lake.webp', replacement: building },
    ] } }
  }
  if (command !== 'serve') {
    return { plugins }
  }

  const environment = loadEnv(mode, process.cwd(), 'API_')
  const apiOrigin = environment.API_ORIGIN
  if (!apiOrigin) {
    throw new Error('请复制 .env.example 为 .env，并设置 API_ORIGIN。')
  }

  return {
    plugins,
    server: {
      proxy: {
        '/api': { target: apiOrigin },
      },
    },
  }
})
