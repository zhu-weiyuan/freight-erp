import { test, expect } from '@playwright/test'
import { testUser } from './helpers'

test.describe('登录', () => {
  test('应该能打开登录页', async ({ page }) => {
    await page.goto('/login')
    await expect(page).toHaveURL(/\/login/)
    await expect(page.locator('input[placeholder*="用户名"], input[type="text"]')).toBeVisible({ timeout: 5000 })
  })

  test('应该能用正确凭证登录', async ({ page }) => {
    await page.goto('/login')
    await page.getByLabel('用户名').fill(testUser.username)
    await page.getByLabel('密码').fill(testUser.password)
    await page.getByRole('button', { name: /登/ }).click()
    // Should redirect to dashboard after login
    await expect(page).toHaveURL(/\/dashboard/, { timeout: 10000 })
  })

  test('错误密码应该显示错误提示', async ({ page }) => {
    await page.goto('/login')
    await page.getByLabel('用户名').fill(testUser.username)
    await page.getByLabel('密码').fill('wrongpassword')
    await page.getByRole('button', { name: /登/ }).click()
    // Should show error message (Element Plus ElMessage)
    await expect(page.locator('.el-message--error, .el-message.error')).toBeVisible({ timeout: 5000 })
  })

  test('未登录访问受保护页面应该重定向到登录页', async ({ page }) => {
    // Clear token to simulate logged-out state
    await page.goto('/')
    await page.evaluate(() => localStorage.removeItem('token'))
    await page.goto('/dashboard')
    await expect(page).toHaveURL(/\/login/, { timeout: 10000 })
  })
})
