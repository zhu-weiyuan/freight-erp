import { test, expect } from '@playwright/test'
import { login } from './helpers'

test.describe('仪表盘', () => {
  test.beforeEach(async ({ page }) => {
    await login(page)
  })

  test('登录后应该重定向到仪表盘', async ({ page }) => {
    // Already logged in via helper
    await expect(page).toHaveURL(/\/dashboard/)
  })

  test('应该能看到统计卡片', async ({ page }) => {
    // Dashboard should have stat cards
    const cards = page.locator('.el-card')
    await expect(cards.first()).toBeVisible({ timeout: 10000 })
  })

  test('应该能看到侧边栏菜单', async ({ page }) => {
    // Sidebar menu items should be visible
    const menuItems = page.locator('.el-menu-item')
    await expect(menuItems.first()).toBeVisible({ timeout: 10000 })
    // Should have at least several menu items
    const count = await menuItems.count()
    expect(count).toBeGreaterThanOrEqual(8)
  })

  test('应该能切换侧边栏菜单项', async ({ page }) => {
    // Click different menu items and verify URL changes
    await page.getByRole('menuitem', { name: '客户管理' }).click()
    await expect(page).toHaveURL(/\/customers/, { timeout: 10000 })

    await page.getByRole('menuitem', { name: '订单管理' }).click()
    await expect(page).toHaveURL(/\/orders/, { timeout: 10000 })

    // Navigate back to dashboard
    await page.getByRole('menuitem', { name: '仪表盘' }).click()
    await expect(page).toHaveURL(/\/dashboard/, { timeout: 10000 })
  })

  test('应该能看到用户信息', async ({ page }) => {
    // User dropdown should be visible in header
    const userInfo = page.locator('.user-info')
    await expect(userInfo).toBeVisible({ timeout: 10000 })
  })
})
