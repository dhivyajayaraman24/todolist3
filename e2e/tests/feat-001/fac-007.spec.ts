import { expect, test } from '@playwright/test';
import {
  accountById,
  expectSavedTasks,
  prepareScenario,
  recordsForCriterion,
  signInPreviewAccount,
} from '../../support/feat001';

test(
  'Same account sees saved tasks in another supported browser session',
  { tag: ['@FEAT-001', '@FAC-007'] },
  async ({ browser, page }, testInfo) => {
    const accountId = 'pilot-populated';
    const tasks = accountById(accountId).tasks;

    await test.step('Given a pilot participant has saved tasks in a supported desktop browser session', async () => {
      expect(recordsForCriterion('FAC-007')).toHaveLength(1);
      await prepareScenario(page, testInfo);
      await signInPreviewAccount(page, accountId);
      await expectSavedTasks(page, tasks);
    });

    let otherPage = page;
    let otherContext = page.context();

    await test.step('When the same participant signs in from another supported desktop browser session', async () => {
      otherContext = await browser.newContext();
      otherPage = await otherContext.newPage();
      await signInPreviewAccount(otherPage, accountId);
    });

    await test.step('Then the same saved tasks are shown there', async () => {
      await expectSavedTasks(otherPage, tasks);
    });

    await test.step('And their last saved completion statuses are unchanged', async () => {
      for (const task of tasks) {
        await expect(
          otherPage.getByRole('listitem').filter({ hasText: task.title }).getByText(
            task.completed ? 'Complete' : 'Incomplete',
          ),
        ).toBeVisible();
      }
      await otherContext.close();
    });
  },
);
