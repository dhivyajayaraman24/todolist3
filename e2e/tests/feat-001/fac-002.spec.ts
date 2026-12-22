import { expect, test } from '@playwright/test';
import {
  expectWelcome,
  prepareScenario,
  recordsForCriterion,
  routeNextCompanySignInTo,
  startCompanySso,
} from '../../support/feat001';

test(
  'Canceled company sign-in returns to a retryable welcome view',
  { tag: ['@FEAT-001', '@FAC-002'] },
  async ({ page }, testInfo) => {
    await test.step('Given a person is on the welcome view', async () => {
      expect(recordsForCriterion('FAC-002')).toHaveLength(2);
      await prepareScenario(page, testInfo);
      await page.goto('/');
      await expectWelcome(page);
    });

    await test.step('When the person starts company sign-in through the app', async () => {
      await routeNextCompanySignInTo(page, 'canceled');
      await startCompanySso(page);
    });

    await test.step('And the company sign-in is canceled before approval', async () => {
      await expect(page.getByRole('alert')).toContainText('Sign-in was canceled');
    });

    await test.step('Then the welcome view explains that sign-in was canceled', async () => {
      await expectWelcome(page);
      await expect(page.getByRole('alert')).toContainText('Sign-in was canceled');
    });

    await test.step('And the person can retry company sign-in', async () => {
      await expect(page.getByRole('button', { name: 'Sign in with company SSO' })).toHaveAttribute(
        'href',
        '/auth/login',
      );
    });
  },
);

test(
  'Provider failure returns to a retryable welcome view',
  { tag: ['@FEAT-001', '@FAC-002'] },
  async ({ page }, testInfo) => {
    await test.step('Given a person is on the welcome view', async () => {
      expect(recordsForCriterion('FAC-002')).toHaveLength(2);
      await prepareScenario(page, testInfo);
      await page.goto('/');
      await expectWelcome(page);
    });

    await test.step('When the person starts company sign-in through the app', async () => {
      await routeNextCompanySignInTo(page, 'failed');
      await startCompanySso(page);
    });

    await test.step('And the company sign-in provider cannot complete the request', async () => {
      await expect(page.getByRole('alert')).toContainText('could not be completed');
    });

    await test.step('Then the welcome view explains that sign-in could not be completed', async () => {
      await expectWelcome(page);
      await expect(page.getByRole('alert')).toContainText('could not be completed');
    });

    await test.step('And the person can retry company sign-in', async () => {
      await expect(page.getByRole('button', { name: 'Sign in with company SSO' })).toHaveAttribute(
        'href',
        '/auth/login',
      );
    });
  },
);
