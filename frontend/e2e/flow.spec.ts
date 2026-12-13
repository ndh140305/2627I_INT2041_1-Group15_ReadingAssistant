import { expect, test } from '@playwright/test'

/**
 * Full flow E2E (A9): register -> login -> upload PDF -> read -> quiz -> dashboard.
 * Requires a running backend + frontend (see playwright.config.ts). The test
 * generates a real PDF on the client via a Blob so no fixture file is needed.
 */
test('register, upload, read and view dashboard', async ({ page }) => {
  const email = `e2e_${Date.now()}@example.com`
  const password = 'password123'

  await page.goto('/register')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Mật khẩu (ít nhất 8 ký tự)').fill(password)
  await page.getByRole('button', { name: 'Tạo tài khoản' }).click()

  await expect(page).toHaveURL(/\/library/)
  await expect(page.getByRole('heading', { name: 'Thư viện của tôi' })).toBeVisible()

  // Build a tiny valid PDF as bytes (starts with %PDF- header).
  const pdfBytes = buildMinimalPdf()
  const fileInput = page.locator('input[type="file"]')
  await fileInput.setInputFiles({
    name: 'sample.pdf',
    mimeType: 'application/pdf',
    buffer: Buffer.from(pdfBytes, 'latin1'),
  })
  await page.getByRole('button', { name: 'Tải lên' }).click()

  // Goes to status page, then eventually ready
  await expect(page).toHaveURL(/\/documents\/.+\/status/)
  await expect(page.getByText('Xử lý xong')).toBeVisible({ timeout: 45_000 })
  await page.getByRole('button', { name: 'Mở tài liệu' }).click()

  await expect(page).toHaveURL(/\/documents\/.+\/read/)
  await expect(page.getByText(/Đoạn 1/)).toBeVisible()

  await page.getByRole('link', { name: '← Quay lại' }).click()
  await expect(page).toHaveURL(/\/library/)
  await page.getByRole('link', { name: 'Dashboard' }).click()
  await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible()
})

function buildMinimalPdf(): string {
  const content = [
    'BT',
    '/F1 12 Tf',
    '72 720 Td',
    '(Reading comprehension depends on many factors. The surface structure of a sentence and) Tj',
    '0 -16 Td',
    '(the familiarity of its words shape how much effort a reader must invest in the text.) Tj',
    'ET',
  ].join('\n')
  const objects = [
    '1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj',
    '2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj',
    '3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj',
    `4 0 obj << /Length ${content.length} >> stream\n${content}\nendstream endobj`,
    '5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj',
  ]
  let pdf = '%PDF-1.4\n'
  const offsets: number[] = []
  for (const obj of objects) {
    offsets.push(pdf.length)
    pdf += obj + '\n'
  }
  const xrefStart = pdf.length
  pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`
  for (const off of offsets) {
    pdf += `${off.toString().padStart(10, '0')} 00000 n \n`
  }
  pdf += `trailer << /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefStart}\n%%EOF`
  return pdf
}
