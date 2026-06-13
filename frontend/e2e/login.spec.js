// E2E 测试：登录页面
import { test, expect } from '@playwright/test'

test.describe('登录页面', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login')
    // 等待页面加载
    await page.waitForLoadState('networkidle')
  })

  test('页面正常加载，显示登录表单', async ({ page }) => {
    // 检查标题或关键元素存在
    await expect(page.locator('input[type="text"], input[placeholder*="用户名"], input[placeholder*="账号"]').first()).toBeVisible({ timeout: 10000 })
    await expect(page.locator('input[type="password"]').first()).toBeVisible({ timeout: 10000 })
    await expect(page.locator('button:has-text("登录"), button:has-text("登 录")').first()).toBeVisible({ timeout: 10000 })
  })

  test('空表单提交显示验证提示', async ({ page }) => {
    // 点击登录按钮（不填写任何内容）
    const loginBtn = page.locator('button:has-text("登录"), button:has-text("登 录")').first()
    await loginBtn.click()
    // 应该看到验证提示（Element Plus 表单验证）
    await expect(page.locator('.el-form-item__error, .el-message--error').first()).toBeVisible({ timeout: 5000 })
  })

  test('错误密码显示错误提示', async ({ page }) => {
    // 填写错误凭据
    const usernameInput = page.locator('input[type="text"], input[placeholder*="用户名"], input[placeholder*="账号"]').first()
    const passwordInput = page.locator('input[type="password"]').first()
    
    await usernameInput.fill('wronguser')
    await passwordInput.fill('wrongpassword')
    
    const loginBtn = page.locator('button:has-text("登录"), button:has-text("登 录")').first()
    await loginBtn.click()
    
    // 应该看到错误消息
    await expect(page.locator('.el-message--error').or(page.locator('.el-message-box')).first()).toBeVisible({ timeout: 10000 })
  })

  test('未登录访问学生页面应重定向到登录页', async ({ page }) => {
    await page.goto('/student/dashboard')
    await page.waitForLoadState('networkidle')
    // 应该被重定向到登录页
    expect(page.url()).toContain('/login')
  })
})
