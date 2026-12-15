import { defineConfig, devices } from '@playwright/test'

/**
 * E2E assumes a running backend (http://localhost:8000) with a PostgreSQL DB
 * and the Vite dev server (http://localhost:5173). Start them with:
 *   docker compose up -d db && (cd backend && alembic upgrade head && uvicorn app.main:app)
 *   (cd frontend && npm run dev)
 * Then: npx playwright test
 */
export default defineConfig({
  testDir: './e2e',
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  retries: 0,
  reporter: 'list',
  use: {
    baseURL: process.env.E2E_BASE_URL || 'http://localhost:5173',
    trace: 'on-first-retry',
  },
  // Start the Vite dev server automatically (CI sets E2E_BASE_URL to match).
  webServer: process.env.E2E_NO_WEBSERVER
    ? undefined
    : {
        command: 'npm run dev -- --port 5173 --strictPort',
        url: 'http://localhost:5173',
        reuseExistingServer: !process.env.CI,
        timeout: 120_000,
      },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
})
