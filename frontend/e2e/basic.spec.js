// E2E 测试：基础功能（健康检查、页面加载）
import { test, expect } from '@playwright/test'

test.describe('基础功能验证', () => {
  test('后端 API 健康检查', async ({ request }) => {
    // 直接调用后端 health 端点
    const response = await request.get('http://localhost:8002/health')
    expect(response.ok()).toBeTruthy()
    const body = await response.json()
    expect(body.status).toBe('ok')
  })

  test('登录 API 返回正确的错误格式', async ({ request }) => {
    const response = await request.post('http://localhost:8002/users/login', {
      data: {
        username: 'nonexistent',
        password: 'wrongpass'
      }
    })
    expect(response.status()).toBe(401)
    const body = await response.json()
    expect(body).toHaveProperty('error')
  })

  test('前端静态资源加载正常', async ({ page }) => {
    await page.goto('/login')
    await page.waitForLoadState('networkidle')
    // 检查没有控制台错误（除了可能的警告）
    const errors = []
    page.on('pageerror', (error) => {
      errors.push(error.message)
    })
    // 重新加载以捕获错误
    await page.reload()
    await page.waitForLoadState('networkidle')
    // 不应该有致命错误
    expect(errors.filter(e => !e.includes('favicon'))).toHaveLength(0)
  })
})
