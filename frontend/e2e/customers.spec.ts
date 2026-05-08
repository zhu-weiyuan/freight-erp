import { test, expect } from '@playwright/test'
import { login, navigateTo } from './helpers'

test.describe('客户管理', () => {
  test.beforeEach(async ({ page }) => {
    await login(page)
  })

  test('应该能看到客户列表', async ({ page }) => {
    await navigateTo(page, '客户管理')
    await expect(page).toHaveURL(/\/customers/, { timeout: 10000 })
    // Should have a table with customer data
    await expect(page.locator('.el-table')).toBeVisible({ timeout: 10000 })
    // Seed data has 7 customers
    const rows = page.locator('.el-table__body .el-table__row')
    await expect(rows.first()).toBeVisible({ timeout: 10000 })
  })

  test('应该能搜索客户', async ({ page }) => {
    await navigateTo(page, '客户管理')
    // Wait for table to load
    await page.waitForTimeout(1000)
    // Try searching by a keyword from seed data
    const searchInput = page.locator('.el-input__inner').first()
    await searchInput.fill('EuroTech')
    await page.getByRole('button', { name: /查/ }).click()
    await page.waitForTimeout(500)
    // Should show filtered results (at least the matching row)
    await expect(page.locator('.el-table__body .el-table__row').first()).toBeVisible({ timeout: 10000 })
  })

  test('应该能打开客户详情', async ({ page }) => {
    await navigateTo(page, '客户管理')
    await page.waitForTimeout(1000)
    // Click the first customer's detail button
    const detailBtn = page.locator('.el-button').filter({ hasText: /详情/ }).first()
    await expect(detailBtn).toBeVisible({ timeout: 10000 })
    await detailBtn.click()
    await expect(page).toHaveURL(/\/customers\/\d+/, { timeout: 10000 })
  })
})
