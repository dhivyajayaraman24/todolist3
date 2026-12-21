import { expect, test } from '@playwright/test';
import { previewCredentials } from '../../support/previewRuntime';
import { recordsForCriterion } from '../../support/seedRecords';

test(
  'Provisioned sign-in opens the signed-in app without advertised credentials',
  { tag: ['@FEAT-000', '@FAC-001'] },
  async ({ page }) => {
    await test.step('Given a provisioned local preview is ready for sign-in', async () => {
      expect(recordsForCriterion('FAC-001')).toHaveLength(1);
      await page.goto('/');
      await expect(page.getByRole('heading', { name: 'Simple To-Do List' })).toBeVisible();
      await expect(page.getByRole('button', { name: 'Sign in' })).toBeVisible();
    });

    await test.step('And the sign-in form is unfilled', async () => {
      await expect(page.getByLabel('Email')).toHaveValue('');
      await expect(page.getByLabel('Password')).toHaveValue('');
    });

    await test.step('And no credentials are advertised in the generated application', async () => {
      await expect(page.getByText(previewCredentials.email)).toHaveCount(0);
      await expect(page.getByText(previewCredentials.password)).toHaveCount(0);
    });

    await test.step('When the user enters the provisioned credentials from runtime preview configuration', async () => {
      await page.getByLabel('Email').fill(previewCredentials.email);
      await page.getByLabel('Password').fill(previewCredentials.password);
      await page.getByRole('button', { name: 'Sign in' }).click();
    });

    await test.step('Then the signed-in application opens', async () => {
      await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible();
      await expect(page.getByRole('region', { name: 'Session ready' })).toBeVisible();
      await expect(page.getByRole('heading', { name: 'Pilot Team Member' })).toBeVisible();
      await expect(page.getByLabel('Task title')).toBeVisible();
    });
  },
);
