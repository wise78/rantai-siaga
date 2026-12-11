import { defineConfig, devices } from '@playwright/test'

const live = process.env.E2E_BASE_URL
const env = {
  DB_PATH: 'var/e2e.db',
  JWT_SECRET: 'e2e-only-secret-not-for-production-0123456789',
  ADMIN_PASSWORD: 'admin-e2e-123',
  JURI_PASSWORD: 'juri-e2e-123',
  MAGMA_MODE: 'replay',
}

export default defineConfig({
  testDir: './tests-e2e',
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  use: { baseURL: live ?? 'http://localhost:5173', trace: 'retain-on-failure', ...devices['Desktop Chrome'] },
  webServer: live
    ? undefined
    : [
        {
          command: 'cd .. && uv run rantai-seed --reset && uv run rantai-worker --once && uv run rantai-api',
          url: 'http://127.0.0.1:8000/healthz',
          env,
          reuseExistingServer: false,
          timeout: 120_000,
        },
        { command: 'npm run dev -- --port 5173 --strictPort', url: 'http://localhost:5173', reuseExistingServer: false },
      ],
})
