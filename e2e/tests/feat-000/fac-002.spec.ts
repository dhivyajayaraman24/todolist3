import { expect, test } from '@playwright/test';
import { previewCredentials } from '../../support/previewRuntime';
import { recordsForCriterion } from '../../support/seedRecords';

test(
  'Failed password can be retried with provisioned credentials',
  { tag: ['@FEAT-000', '@FAC-002'] },
  async ({ page }) => {
    await test.step('Given a provisioned local preview is ready for sign-in', async () => {
      expect(recordsForCriterion('FAC-002')).toHaveLength(2);
      await page.goto('/');
      await expect(page.getByRole('heading', { name: 'Simple To-Do List' })).toBeVisible();
      await expect(page.getByRole('button', { name: 'Sign in' })).toBeVisible();
    });

    await test.step('When the user enters an incorrect password attempt', async () => {
      await page.getByLabel('Email').fill(previewCredentials.email);
      await page.getByLabel('Password').fill(`${previewCredentials.password}-incorrect`);
      await page.getByRole('button', { name: 'Sign in' }).click();
    });

    await test.step('Then the user remains signed out with a retryable error', async () => {
      await expect(page.getByRole('alert')).toHaveText('Sign-in was not accepted.');
      await expect(page.getByRole('button', { name: 'Sign in' })).toBeEnabled();
      await expect(page.getByLabel('Email')).toBeVisible();
      await expect(page.getByLabel('Password')).toBeVisible();
      await expect(page.getByRole('button', { name: 'Sign out' })).toHaveCount(0);
    });

    await test.step('When the user retries with the provisioned credentials from runtime preview configuration', async () => {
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
