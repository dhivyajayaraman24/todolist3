import { expect, test } from '@playwright/test';
import {
  accountById,
  expectTaskStatus,
  prepareScenario,
  recordsForCriterion,
  signInPreviewAccount,
  signOut,
} from '../../support/feat001';

test(
  'Completion remains saved after a new sign-in',
  { tag: ['@FEAT-001', '@FAC-008'] },
  async ({ page }, testInfo) => {
    const accountId = 'pilot-populated';
    const task = accountById(accountId).tasks.find((item) => !item.completed)!;

    await test.step('Given a pilot participant is signed in with an incomplete saved task', async () => {
      expect(recordsForCriterion('FAC-008')).toHaveLength(2);
      await prepareScenario(page, testInfo);
      await signInPreviewAccount(page, accountId);
      await expectTaskStatus(page, task.title, false);
    });

    await test.step('When the participant marks the task complete', async () => {
      await page.getByRole('button', { name: `Toggle completion for ${task.title}` }).click();
    });

    await test.step('Then the task is shown as complete', async () => {
      await expectTaskStatus(page, task.title, true);
    });

    await test.step('When the participant signs out and signs in again', async () => {
      await signOut(page);
      await signInPreviewAccount(page, accountId);
    });

    await test.step('Then the task is still shown as complete', async () => {
      await expectTaskStatus(page, task.title, true);
    });
  },
);

test(
  'Reopening remains saved after a new sign-in',
  { tag: ['@FEAT-001', '@FAC-008'] },
  async ({ page }, testInfo) => {
    const accountId = 'pilot-populated';
    const task = accountById(accountId).tasks.find((item) => item.completed)!;

    await test.step('Given a pilot participant is signed in with a complete saved task', async () => {
      expect(recordsForCriterion('FAC-008')).toHaveLength(2);
      await prepareScenario(page, testInfo);
      await signInPreviewAccount(page, accountId);
      await expectTaskStatus(page, task.title, true);
    });

    await test.step('When the participant marks the task incomplete', async () => {
      await page.getByRole('button', { name: `Toggle completion for ${task.title}` }).click();
    });

    await test.step('Then the task is shown as incomplete', async () => {
      await expectTaskStatus(page, task.title, false);
    });

    await test.step('When the participant signs out and signs in again', async () => {
      await signOut(page);
      await signInPreviewAccount(page, accountId);
    });

    await test.step('Then the task is still shown as incomplete', async () => {
      await expectTaskStatus(page, task.title, false);
    });
  },
);
