import { expect, test } from '@playwright/test';
import {
  accountById,
  expectSavedTasks,
  prepareScenario,
  recordsForCriterion,
  signInPreviewAccount,
} from '../../support/feat001';

test(
  'Empty task list shows the no tasks message',
  { tag: ['@FEAT-001', '@FAC-006'] },
  async ({ page }, testInfo) => {
    await test.step('Given a pilot participant with no saved tasks is signed in', async () => {
      expect(recordsForCriterion('FAC-006')).toHaveLength(2);
      await prepareScenario(page, testInfo);
      await signInPreviewAccount(page, 'pilot-empty');
    });

    await test.step('When My tasks opens', async () => {
      await expect(page.getByRole('heading', { name: 'My tasks' })).toBeVisible();
    });

    await test.step('Then the saved tasks area says "No tasks yet"', async () => {
      await expect(page.getByRole('heading', { name: 'No tasks yet' })).toBeVisible();
      await expect(page.getByRole('list', { name: 'Saved tasks' })).toHaveCount(0);
    });
  },
);

test(
  'Populated task list shows complete and incomplete labels together',
  { tag: ['@FEAT-001', '@FAC-006'] },
  async ({ page }, testInfo) => {
    const accountId = 'pilot-populated';

    await test.step('Given a pilot participant with complete and incomplete saved tasks is signed in', async () => {
      expect(recordsForCriterion('FAC-006')).toHaveLength(2);
      await prepareScenario(page, testInfo);
      await signInPreviewAccount(page, accountId);
    });

    await test.step('When My tasks opens', async () => {
      await expect(page.getByRole('heading', { name: 'My tasks' })).toBeVisible();
      await expect(page.getByRole('heading', { name: 'Saved tasks' })).toBeVisible();
    });

    await test.step('Then the Saved tasks list shows each saved task', async () => {
      await expectSavedTasks(page, accountById(accountId).tasks);
    });

    await test.step('And complete tasks are labeled complete', async () => {
      await expect(page.getByRole('list', { name: 'Saved tasks' }).getByText('Complete')).toBeVisible();
    });

    await test.step('And incomplete tasks are labeled incomplete', async () => {
      await expect(page.getByRole('list', { name: 'Saved tasks' }).getByText('Incomplete')).toHaveCount(2);
    });
  },
);
