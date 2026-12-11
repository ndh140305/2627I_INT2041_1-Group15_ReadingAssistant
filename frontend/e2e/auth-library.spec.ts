import { test, expect } from '@playwright/test'

test('login, library, and protected status route', async ({ page }) => {
  await page.goto('/library')
  await expect(page).toHaveURL(/\/login/)

  await page.goto('/register')
  await expect(page.getByRole('heading', { name: 'Tạo tài khoản' })).toBeVisible()

  await page.goto('/login')
  await expect(page.getByRole('heading', { name: 'Đăng nhập' })).toBeVisible()
})
