import { defineConfig } from '@playwright/test';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const database = join(mkdtempSync(join(tmpdir(), 'tnav-browser-')), 'test.db');

export default defineConfig({
  testDir: './tests',
  use: {
    baseURL: 'http://127.0.0.1:15173',
    launchOptions: { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE },
  },
  webServer: [
    {
      command: '.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 18080',
      cwd: '../backend',
      env: {
        APP_ENV: 'test',
        LLM_ENABLED: 'false',
        DEMO_ENABLED: 'true',
        DATABASE_URL: `sqlite:///${database}`,
      },
      url: 'http://127.0.0.1:18080/api/health',
    },
    {
      command: 'npm run dev -- --host 127.0.0.1 --port 15173 --strictPort',
      env: { TNAV_API_TARGET: 'http://127.0.0.1:18080' },
      url: 'http://127.0.0.1:15173',
    },
  ],
});
