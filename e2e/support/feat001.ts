import { expect, Page, TestInfo } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

export type SeedTask = {
  id: string;
  title: string;
  completed: boolean;
};

type Account = {
  displayName: string;
  verifiedSubject: string;
  tasks: SeedTask[];
};

type SeedFile = {
  accounts: Record<string, Account>;
  cases: Record<string, Record<string, unknown>>;
  expectedTaskRecords: Record<string, SeedTask>;
  failureCases: Record<string, { expectedFeedback: string }>;
  inputs: Record<string, { title: string }>;
  scenarios: Record<string, string[]>;
};

const e2eRoot = path.resolve(__dirname, '..');
const projectRoot = path.resolve(e2eRoot, '..');
const databasePath = path.resolve(e2eRoot, '.tmp', 'playwright-preview.sqlite3');
const seedPath = path.resolve(
  e2eRoot,
  'fixtures',
  'feat-001-private-to-do-list-with-company-login.seed.json',
);
let nextCompanySignInOutcome: string | null = null;

export const previewPassword = 'ChangeMe-Feature001-Preview-Only-2026';

export function featureSeed(): SeedFile {
  return JSON.parse(fs.readFileSync(seedPath, 'utf8')) as SeedFile;
}

export function caseRecord(caseId: string): Record<string, unknown> {
  const record = featureSeed().cases[caseId];
  if (!record) {
    throw new Error(`Missing FEAT-001 seed case ${caseId}.`);
  }
  return record;
}

export function recordsForCriterion(facId: string): Record<string, unknown>[] {
  const seed = featureSeed();
  const caseIds = seed.scenarios[facId];
  if (!caseIds) {
    throw new Error(`Missing FEAT-001 scenario map for ${facId}.`);
  }
  return caseIds.map((caseId) => caseRecord(caseId));
}

export function accountById(accountId: string): Account {
  const account = featureSeed().accounts[accountId];
  if (!account) {
    throw new Error(`Missing FEAT-001 account ${accountId}.`);
  }
  return account;
}

export function accountEmail(accountId: string): string {
  return `${accountById(accountId).verifiedSubject}@buildiq.local`;
}

export function inputTitle(inputId: string): string {
  return featureSeed().inputs[inputId].title;
}

export function expectedTask(recordId: string): SeedTask {
  return featureSeed().expectedTaskRecords[recordId];
}

export function resetFeature001Data(): void {
  const venvPython = path.resolve(e2eRoot, '.tmp', 'backend-venv', 'bin', 'python');
  const python = fs.existsSync(venvPython) ? venvPython : 'python';
  execFileSync(python, [path.resolve(e2eRoot, 'support', 'seed_feat_001.py')], {
    cwd: projectRoot,
    env: {
      ...process.env,
      APP_ENVIRONMENT: 'local_preview',
      DATABASE_URL: `sqlite:///${databasePath}`,
      PREVIEW_ACCESS_ENABLED: 'true',
    },
    stdio: 'pipe',
  });
}

export async function prepareScenario(page: Page, testInfo: TestInfo): Promise<void> {
  resetFeature001Data();
  await page.context().clearCookies();
  await page.addInitScript(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
  });
  testInfo.annotations.push({ type: 'seed', description: seedPath });
}

export async function signInPreviewAccount(page: Page, accountId: string): Promise<void> {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'One place for your tasks.' })).toBeVisible();
  await page.getByLabel('Email').fill(accountEmail(accountId));
  await page.getByLabel('Password').fill(previewPassword);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
}

export async function expectMyTasksOpen(page: Page, accountId: string): Promise<void> {
  await expect(page.getByRole('heading', { name: 'My tasks' })).toBeVisible();
  await expect(page.getByText(`Signed in as ${accountById(accountId).displayName}`)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible();
}

export async function expectWelcome(page: Page): Promise<void> {
  await expect(page.getByRole('heading', { name: 'One place for your tasks.' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Sign in with company SSO' })).toBeVisible();
}

export async function expectSavedTasks(page: Page, tasks: SeedTask[]): Promise<void> {
  const list = page.getByRole('list', { name: 'Saved tasks' });
  await expect(list.getByRole('listitem')).toHaveCount(tasks.length);
  for (const task of tasks) {
    await expectTaskStatus(page, task.title, task.completed);
  }
}

export async function expectTaskStatus(
  page: Page,
  title: string,
  completed: boolean,
): Promise<void> {
  const item = page.getByRole('listitem').filter({ hasText: title });
  await expect(item).toBeVisible();
  await expect(item.getByText(completed ? 'Complete' : 'Incomplete')).toBeVisible();
  await expect(item.getByRole('button', { name: `Toggle completion for ${title}` })).toHaveAttribute(
    'aria-pressed',
    String(completed),
  );
}

export async function signOut(page: Page): Promise<void> {
  await page.getByRole('button', { name: 'Sign out' }).click();
  await expectWelcome(page);
}

export async function routeNextCompanySignInTo(page: Page, outcome: string): Promise<void> {
  nextCompanySignInOutcome = outcome;
  await page.route('**/auth/login', async (route) => {
    await route.fulfill({
      status: 204,
      body: '',
    });
  }, { times: 1 });
}

export async function startCompanySso(page: Page): Promise<void> {
  const outcome = nextCompanySignInOutcome;
  nextCompanySignInOutcome = null;

  if (!outcome) {
    await page.getByRole('button', { name: 'Sign in with company SSO' }).click();
    return;
  }

  await Promise.all([
    page.waitForRequest('**/auth/login'),
    page.getByRole('button', { name: 'Sign in with company SSO' }).click({ noWaitAfter: true }),
  ]);
  await page.goto(`/?signin=${outcome}`);
}

export async function useFixedTaskId(page: Page, taskId: string): Promise<void> {
  await page.addInitScript((id) => {
    Object.defineProperty(window.crypto, 'randomUUID', {
      configurable: true,
      value: () => id,
    });
  }, taskId);
}
