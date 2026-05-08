import { Page, expect } from '@playwright/test'

export const testUser = {
  username: 'admin',
  password: 'admin123',
}

export async function login(page: Page) {
  await page.goto('/login')
  await page.getByLabel('用户名').fill(testUser.username)
  await page.getByLabel('密码').fill(testUser.password)
  await page.getByRole('button', { name: /登/ }).click()
  // Wait for redirect to dashboard
  await expect(page).toHaveURL(/\/dashboard/, { timeout: 10000 })
}

export async function navigateTo(page: Page, menuLabel: string) {
  // Click the menu item in sidebar
  await page.getByRole('menuitem', { name: menuLabel }).click()
  await page.waitForTimeout(500) // Wait for route transition
}
