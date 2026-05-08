import { test, expect } from '@playwright/test'
import { login, navigateTo } from './helpers'

test.describe('订单管理', () => {
  test.beforeEach(async ({ page }) => {
    await login(page)
  })

  test('应该能看到订单列表', async ({ page }) => {
    await navigateTo(page, '订单管理')
    await expect(page).toHaveURL(/\/orders/, { timeout: 10000 })
    // Should have a table with order data
    await expect(page.locator('.el-table')).toBeVisible({ timeout: 10000 })
    const rows = page.locator('.el-table__body .el-table__row')
    await expect(rows.first()).toBeVisible({ timeout: 10000 })
  })

  test('应该能打开订单详情', async ({ page }) => {
    await navigateTo(page, '订单管理')
    await page.waitForTimeout(1000)
    // Click the first order's detail button
    const detailBtn = page.locator('.el-button').filter({ hasText: /详情/ }).first()
    await expect(detailBtn).toBeVisible({ timeout: 10000 })
    await detailBtn.click()
    await expect(page).toHaveURL(/\/orders\/\d+/, { timeout: 10000 })
  })

  test('应该能看到订单状态标签', async ({ page }) => {
    await navigateTo(page, '订单管理')
    await page.waitForTimeout(1000)
    // Orders should have status tags
    const statusTags = page.locator('.el-table__body .el-tag')
    await expect(statusTags.first()).toBeVisible({ timeout: 10000 })
  })
})
