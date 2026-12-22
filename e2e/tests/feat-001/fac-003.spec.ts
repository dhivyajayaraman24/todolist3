import { expect, test } from '@playwright/test';
import {
  expectMyTasksOpen,
  expectWelcome,
  prepareScenario,
  recordsForCriterion,
  signInPreviewAccount,
} from '../../support/feat001';

test(
  'Signing out protects the task list until another authorized sign-in',
  { tag: ['@FEAT-001', '@FAC-003'] },
  async ({ page }, testInfo) => {
    const accountId = 'pilot-populated';

    await test.step('Given a pilot participant is signed in and viewing My tasks', async () => {
      expect(recordsForCriterion('FAC-003')).toHaveLength(1);
      await prepareScenario(page, testInfo);
      await signInPreviewAccount(page, accountId);
      await expectMyTasksOpen(page, accountId);
    });

    await test.step('When the participant signs out', async () => {
      await page.getByRole('button', { name: 'Sign out' }).click();
    });

    await test.step('Then the welcome view is shown', async () => {
      await expectWelcome(page);
    });

    await test.step('When the participant reopens My tasks without signing in again', async () => {
      await page.goto('/');
    });

    await test.step('Then the task list is not shown', async () => {
      await expectWelcome(page);
      await expect(page.getByRole('heading', { name: 'My tasks' })).toHaveCount(0);
      await expect(page.getByRole('list', { name: 'Saved tasks' })).toHaveCount(0);
    });

    await test.step('When the participant signs in through company sign-in again', async () => {
      await signInPreviewAccount(page, accountId);
    });

    await test.step('Then My tasks opens for that participant', async () => {
      await expectMyTasksOpen(page, accountId);
    });
  },
);
