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
  'Valid title adds one incomplete task',
  { tag: ['@FEAT-001', '@FAC-004'] },
  async ({ page }, testInfo) => {
    const accountId = 'pilot-populated';
    const newTask = expectedTask('new-valid-task');

    await test.step('Given a pilot participant is signed in with a saved task list', async () => {
      expect(recordsForCriterion('FAC-004')).toHaveLength(2);
      await prepareScenario(page, testInfo);
      await useFixedTaskId(page, newTask.id);
      await signInPreviewAccount(page, accountId);
      await expectSavedTasks(page, accountById(accountId).tasks);
    });

    await test.step('When the participant submits a new task title', async () => {
      await page.getByLabel(/Task title/).fill(inputTitle('valid-task-title'));
      await page.getByRole('button', { name: 'Add task' }).click();
    });

    await test.step('Then one new incomplete task is added to the saved tasks list', async () => {
      await expect(page.getByRole('list', { name: 'Saved tasks' }).getByRole('listitem')).toHaveCount(4);
      await expectTaskStatus(page, newTask.title, false);
    });
  },
);

test(
  'Empty and whitespace-only titles are rejected without adding tasks',
  { tag: ['@FEAT-001', '@FAC-004'] },
  async ({ page }, testInfo) => {
    const accountId = 'pilot-populated';

    await test.step('Given a pilot participant is signed in with a saved task list', async () => {
      expect(recordsForCriterion('FAC-004')).toHaveLength(2);
      await prepareScenario(page, testInfo);
      await signInPreviewAccount(page, accountId);
      await expectSavedTasks(page, accountById(accountId).tasks);
    });

    await test.step('When the participant submits an empty task title', async () => {
      await page.getByLabel(/Task title/).fill(inputTitle('empty-task-title'));
      await page.getByRole('button', { name: 'Add task' }).click();
    });

    await test.step('Then the form shows "Enter a task title."', async () => {
      await expect(page.getByRole('alert')).toHaveText('Enter a task title.');
    });

    await test.step('And no task is added', async () => {
      await expectSavedTasks(page, accountById(accountId).tasks);
    });

    await test.step('When the participant submits a title containing only spaces', async () => {
      await page.getByLabel(/Task title/).fill(inputTitle('whitespace-task-title'));
      await page.getByRole('button', { name: 'Add task' }).click();
    });

    await test.step('Then the form shows "Enter a task title."', async () => {
      await expect(page.getByRole('alert')).toHaveText('Enter a task title.');
    });

    await test.step('And no task is added', async () => {
      await expectSavedTasks(page, accountById(accountId).tasks);
    });
  },
);
