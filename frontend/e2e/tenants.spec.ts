import { test, expect } from '@playwright/test'
import { login, navigateTo } from './helpers'

test.describe('租户管理', () => {
  test.beforeEach(async ({ page }) => {
    await login(page)
  })

  test('应该能看到租户列表', async ({ page }) => {
    await navigateTo(page, '租户管理')
    await expect(page).toHaveURL(/\/tenants/, { timeout: 10000 })
    // Should have a table with tenant data
    await expect(page.locator('.el-table')).toBeVisible({ timeout: 10000 })
    const rows = page.locator('.el-table__body .el-table__row')
    await expect(rows.first()).toBeVisible({ timeout: 10000 })
  })

  test('应该能切换到配额管理标签页', async ({ page }) => {
    await navigateTo(page, '租户管理')
    await page.waitForTimeout(500)
    // Click the quota tab
    await page.getByRole('tab', { name: /配额/ }).click()
    await page.waitForTimeout(1000)
    // Should show quota overview cards
    await expect(page.locator('.quota-overview-card').first()).toBeVisible({ timeout: 10000 })
    // Should have quota detail table
    await expect(page.locator('.el-table')).toBeVisible({ timeout: 10000 })
  })

  test('应该能打开租户详情', async ({ page }) => {
    await navigateTo(page, '租户管理')
    await page.waitForTimeout(1000)
    // Click the first tenant's detail button
    const detailBtn = page.locator('.el-button').filter({ hasText: /详情/ }).first()
    await expect(detailBtn).toBeVisible({ timeout: 10000 })
    await detailBtn.click()
    await expect(page).toHaveURL(/\/tenants\/\d+/, { timeout: 10000 })
  })

  test('应该能看到配额进度条', async ({ page }) => {
    await navigateTo(page, '租户管理')
    await page.waitForTimeout(500)
    // Switch to quota tab
    await page.getByRole('tab', { name: /配额/ }).click()
    await page.waitForTimeout(1500)
    // Should show progress bars in quota table
    const progressBar = page.locator('.el-progress')
    await expect(progressBar.first()).toBeVisible({ timeout: 10000 })
  })
})
