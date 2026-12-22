import { expect, test } from '@playwright/test';
import {
  accountById,
  expectMyTasksOpen,
  expectSavedTasks,
  expectWelcome,
  prepareScenario,
  recordsForCriterion,
  routeNextCompanySignInTo,
  signInPreviewAccount,
  startCompanySso,
} from '../../support/feat001';

test(
  'Pilot participant signs in and opens My tasks',
  { tag: ['@FEAT-001', '@FAC-001'] },
  async ({ page }, testInfo) => {
    const accountId = 'pilot-populated';

    await test.step('Given a pilot participant is on the welcome view', async () => {
      expect(recordsForCriterion('FAC-001')).toHaveLength(2);
      await prepareScenario(page, testInfo);
      await page.goto('/');
      await expectWelcome(page);
    });

    await test.step('When the participant starts company sign-in through the app', async () => {
      await page.getByLabel('Email').fill(`${accountById(accountId).verifiedSubject}@buildiq.local`);
      await page.getByLabel('Password').fill('ChangeMe-Feature001-Preview-Only-2026');
      await page.getByRole('button', { name: 'Sign in', exact: true }).click();
    });

    await test.step('And company sign-in confirms the participant is in the pilot', async () => {
      await expectMyTasksOpen(page, accountId);
    });

    await test.step('Then My tasks opens for that participant', async () => {
      await expectMyTasksOpen(page, accountId);
    });

    await test.step('And the saved tasks for that participant are shown', async () => {
      await expectSavedTasks(page, accountById(accountId).tasks);
    });
  },
);

test(
  'Employee outside the pilot is denied and can try again',
  { tag: ['@FEAT-001', '@FAC-001'] },
  async ({ page }, testInfo) => {
    await test.step('Given an employee outside the pilot is on the welcome view', async () => {
      expect(recordsForCriterion('FAC-001')).toHaveLength(2);
      await prepareScenario(page, testInfo);
      await page.goto('/');
      await expectWelcome(page);
    });

    await test.step('When the employee starts company sign-in through the app', async () => {
      await routeNextCompanySignInTo(page, 'denied');
      await startCompanySso(page);
    });

    await test.step('And company sign-in confirms the employee is not in the pilot', async () => {
      await expect(page.getByRole('alert')).toContainText('not in the pilot group');
    });

    await test.step('Then the welcome view explains that access is limited to pilot participants', async () => {
      await expectWelcome(page);
      await expect(page.getByRole('alert')).toContainText('not in the pilot group');
    });

    await test.step('And the employee can start company sign-in again', async () => {
      await expect(page.getByRole('button', { name: 'Sign in with company SSO' })).toHaveAttribute(
        'href',
        '/auth/login',
      );
    });
  },
);
