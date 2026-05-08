import { test, expect } from '@playwright/test'
import { login, navigateTo } from './helpers'

test.describe('全局搜索', () => {
  test.beforeEach(async ({ page }) => {
    await login(page)
  })

  test('应该能打开搜索页面', async ({ page }) => {
    await navigateTo(page, '全局搜索')
    await expect(page).toHaveURL(/\/search/, { timeout: 10000 })
    // Should show search input
    const searchInput = page.locator('.el-input__inner').first()
    await expect(searchInput).toBeVisible({ timeout: 10000 })
  })

  test('应该能执行搜索并显示结果区域', async ({ page }) => {
    await navigateTo(page, '全局搜索')
    const searchInput = page.locator('.el-input__inner').first()
    await searchInput.fill('admin')
    await page.getByRole('button', { name: /搜索/ }).click()
    await page.waitForTimeout(1000)
    // Should show either results or empty state
    const resultsArea = page.locator('.results')
    await expect(resultsArea).toBeVisible({ timeout: 10000 })
  })

  test('搜索框应该支持回车搜索', async ({ page }) => {
    await navigateTo(page, '全局搜索')
    const searchInput = page.locator('.el-input__inner').first()
    await searchInput.fill('test')
    await searchInput.press('Enter')
    await page.waitForTimeout(1000)
    // Should show results area
    const resultsArea = page.locator('.results')
    await expect(resultsArea).toBeVisible({ timeout: 10000 })
  })

  test('空搜索应该显示提示', async ({ page }) => {
    await navigateTo(page, '全局搜索')
    // Initial state should show empty prompt
    const emptyState = page.locator('.el-empty')
    await expect(emptyState).toBeVisible({ timeout: 10000 })
  })
})
