import { expect, test } from '@playwright/test';
import {
  accountById,
  expectSavedTasks,
  expectTaskStatus,
  expectedTask,
  inputTitle,
  prepareScenario,
  recordsForCriterion,
  signInPreviewAccount,
  useFixedTaskId,
} from '../../support/feat001';

test(
  'Failed task creation keeps the draft and retry saves one task',
  { tag: ['@FEAT-001', '@FAC-005'] },
  async ({ page }, testInfo) => {
    const accountId = 'pilot-populated';
    const newTask = expectedTask('new-valid-task');
    const title = inputTitle('valid-task-title');

    await test.step('Given a pilot participant is signed in with a saved task list', async () => {
      expect(recordsForCriterion('FAC-005')).toHaveLength(1);
      await prepareScenario(page, testInfo);
      await useFixedTaskId(page, newTask.id);
      await signInPreviewAccount(page, accountId);
      await expectSavedTasks(page, accountById(accountId).tasks);
    });

    await test.step('And a new task title has been entered', async () => {
      await page.getByLabel(/Task title/).fill(title);
    });

    await test.step('When saving the new task fails', async () => {
      await page.route('**/api/v1/tasks', async (route) => {
        if (route.request().method() === 'POST') {
          await route.abort('failed');
        } else {
          await route.continue();
        }
      }, { times: 1 });
      await page.getByRole('button', { name: 'Add task' }).click();
    });

    await test.step('Then the form shows that the task could not be saved', async () => {
      await expect(page.getByRole('alert')).toContainText(/save the task/i);
    });

    await test.step('And the entered title remains in the form', async () => {
      await expect(page.getByLabel(/Task title/)).toHaveValue(title);
    });

    await test.step('And the confirmed saved tasks list is unchanged', async () => {
      await expectSavedTasks(page, accountById(accountId).tasks);
    });

    await test.step('When the participant retries saving the task', async () => {
      await page.getByRole('button', { name: 'Add task' }).click();
    });

    await test.step('Then one new incomplete task is added without retyping the title', async () => {
      await expect(page.getByRole('list', { name: 'Saved tasks' }).getByRole('listitem')).toHaveCount(4);
      await expectTaskStatus(page, newTask.title, false);
      await expect(page.getByLabel(/Task title/)).toHaveValue('');
    });
  },
);
