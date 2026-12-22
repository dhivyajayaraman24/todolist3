import { defineConfig, devices } from '@playwright/test';
import path from 'node:path';
import { previewEnvironment } from './support/previewRuntime';

const frontendPort = 5173;
const backendPort = 8000;
const databasePath = path.resolve(__dirname, '.tmp', 'playwright-preview.sqlite3');
const backendCommand = [
  'mkdir -p ../e2e/.tmp',
  'test -x ../e2e/.tmp/backend-venv/bin/python || python -m venv ../e2e/.tmp/backend-venv',
  '../e2e/.tmp/backend-venv/bin/python -m pip install -r requirements.txt',
  'rm -f ../e2e/.tmp/playwright-preview.sqlite3',
  '../e2e/.tmp/backend-venv/bin/python -m api.seed_demo_access',
  '../e2e/.tmp/backend-venv/bin/python ../e2e/support/seed_feat_001.py',
  '../e2e/.tmp/backend-venv/bin/python -m uvicorn api.main:app --host 127.0.0.1 --port 8000',
].join(' && ');
const frontendCommand = [
  'test -d node_modules || npm install',
  'npm run dev -- --host 127.0.0.1 --port 5173',
].join(' && ');

export default defineConfig({
  testDir: './tests',
  workers: 1,
  fullyParallel: false,
  retries: 0,
  use: {
    baseURL: `http://127.0.0.1:${frontendPort}`,
    headless: true,
    trace: 'on',
    screenshot: 'on',
    video: 'on',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  webServer: [
    {
      command: `bash -lc ${JSON.stringify(backendCommand)}`,
      cwd: '../backend',
      env: {
        ...previewEnvironment,
        DATABASE_URL: `sqlite:///${databasePath}`,
      },
      url: `http://127.0.0.1:${backendPort}/api/health`,
      reuseExistingServer: false,
      timeout: 180000,
    },
    {
      command: `bash -lc ${JSON.stringify(frontendCommand)}`,
      cwd: '../frontend',
      url: `http://127.0.0.1:${frontendPort}/`,
      reuseExistingServer: false,
      timeout: 180000,
    },
  ],
});
