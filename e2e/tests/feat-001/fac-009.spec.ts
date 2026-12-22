import { expect, test } from '@playwright/test';
import {
  accountById,
  expectTaskStatus,
  prepareScenario,
  recordsForCriterion,
  signInPreviewAccount,
} from '../../support/feat001';

test(
  'Failed completion save keeps last saved status and retry persists the change',
  { tag: ['@FEAT-001', '@FAC-009'] },
  async ({ page }, testInfo) => {
    const accountId = 'pilot-populated';
    const task = accountById(accountId).tasks.find((item) => !item.completed)!;

    await test.step('Given a pilot participant is signed in with an incomplete saved task', async () => {
      expect(recordsForCriterion('FAC-009')).toHaveLength(1);
      await prepareScenario(page, testInfo);
      await signInPreviewAccount(page, accountId);
      await expectTaskStatus(page, task.title, false);
    });

    await test.step('When the participant marks the task complete and saving the change fails', async () => {
      await page.route(`**/api/v1/tasks/${task.id}`, async (route) => {
        if (route.request().method() === 'PATCH') {
          await route.abort('failed');
        } else {
          await route.continue();
        }
      }, { times: 1 });
      await page.getByRole('button', { name: `Toggle completion for ${task.title}` }).click();
    });

    await test.step('Then the task shows that the completion change could not be saved', async () => {
      const item = page.getByRole('listitem').filter({ hasText: task.title });
      await expect(item.getByRole('alert')).toContainText(/save the change/i);
    });

    await test.step('And the task remains shown with its last saved incomplete status', async () => {
      await expectTaskStatus(page, task.title, false);
    });

    await test.step('When the participant retries marking the task complete', async () => {
      const item = page.getByRole('listitem').filter({ hasText: task.title });
      await item.getByRole('button', { name: 'Retry' }).click();
    });

    await test.step('Then the task is saved and shown as complete', async () => {
      await expectTaskStatus(page, task.title, true);
    });
  },
);
