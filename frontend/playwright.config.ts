import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: './e2e',
  use: { baseURL: 'http://127.0.0.1:8765', viewport: { width: 1280, height: 900 } },
  workers: 1
})
