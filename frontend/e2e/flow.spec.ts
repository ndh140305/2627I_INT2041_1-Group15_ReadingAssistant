import { expect, test } from '@playwright/test'

/**
 * Full flow E2E (A9): register -> upload PDF -> read -> support -> 2-round quiz -> dashboard.
 * Requires a running backend + frontend (see playwright.config.ts). The test
 * generates a real PDF on the client via a Blob so no fixture file is needed.
 */
test('register, upload, read, support, 2-round quiz and view dashboard', async ({ page }) => {
  const email = `e2e_${Date.now()}@example.com`
  const password = 'password123'

  await page.goto('/register')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Mật khẩu', { exact: true }).fill(password)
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

  // Select the first paragraph and open SupportPanel
  await page.locator('article[data-paragraph-id]').first().click()
  await page.getByRole('button', { name: 'Hỗ trợ đoạn này' }).click()
  const supportDialog = page.getByRole('dialog', { name: 'Hỗ trợ đọc' })
  await expect(supportDialog).toBeVisible()
  await expect(supportDialog.getByText('Đang tạo nội dung…')).toBeHidden({ timeout: 20_000 })

  // Open 2-round Quiz via the dedicated toolbar button
  await page.getByRole('button', { name: 'Làm bài kiểm tra (Quiz)' }).first().click()
  const quizDialog = page.getByRole('dialog', { name: 'Câu hỏi kiểm tra' })
  await expect(quizDialog).toBeVisible()
  await expect(quizDialog.getByText(/Kiểm tra hiểu bài.*vòng 1/)).toBeVisible()
  await expect(quizDialog.getByText('Đang tạo câu hỏi…')).toBeHidden({ timeout: 20_000 })

  // Round 1: submit a deliberate wrong answer to trigger Round 2
  const fillInput = quizDialog.getByLabel('Điền từ còn thiếu')
  if (await fillInput.isVisible()) {
    await fillInput.fill('wrong_answer_e2e')
  } else {
    const distractor = quizDialog.locator('.quiz-option', { hasText: /không|bác bỏ|not/i }).first()
    if (await distractor.isVisible()) {
      await distractor.click()
    } else {
      await quizDialog.locator('.quiz-option').first().click()
    }
  }
  await quizDialog.getByRole('button', { name: 'Nộp' }).click()
  await expect(quizDialog.getByText(/Chính xác!|Chưa đúng\./)).toBeVisible()

  // Round 2 (when Round 1 was wrong)
  const round2Btn = quizDialog.getByRole('button', { name: /Thử vòng 2/ })
  if (await round2Btn.isVisible()) {
    await expect(quizDialog.getByText(/Câu nguồn:/)).toBeVisible()
    await round2Btn.click()
    await expect(quizDialog.getByText(/Kiểm tra hiểu bài.*vòng 2/)).toBeVisible()
    await expect(quizDialog.getByText('Đang tạo câu hỏi…')).toBeHidden({ timeout: 20_000 })

    const r2Fill = quizDialog.getByLabel('Điền từ còn thiếu')
    if (await r2Fill.isVisible()) {
      await r2Fill.fill('comprehension')
    } else {
      await quizDialog.locator('.quiz-option').first().click()
    }
    await quizDialog.getByRole('button', { name: 'Nộp' }).click()
    await expect(quizDialog.getByText(/Chính xác!|Chưa đúng\./)).toBeVisible()
    await expect(quizDialog.getByText('Đã hoàn tất 2 vòng cho đoạn này.')).toBeVisible()
  }
  await quizDialog.getByRole('button', { name: 'Đóng' }).first().click()
  await expect(quizDialog).toBeHidden()

  // Re-opening Quiz on the same paragraph should load existing quiz instead of 409 error
  await page.getByRole('button', { name: 'Làm bài kiểm tra (Quiz)' }).first().click()
  await expect(quizDialog).toBeVisible()
  await expect(quizDialog.getByText('Vòng này đã tồn tại')).toHaveCount(0)
  await expect(quizDialog.getByText(/Chính xác!|Chưa đúng\./)).toBeVisible()
  await quizDialog.getByRole('button', { name: 'Đóng' }).first().click()
  await expect(quizDialog).toBeHidden()

  // Verify Dashboard reflects the session activity
  await page.getByRole('link', { name: '← Quay lại' }).click()
  await expect(page).toHaveURL(/\/library/)
  await page.getByRole('link', { name: 'Tiến độ' }).click()
  await expect(page).toHaveURL(/\/dashboard/)
  await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible()
  await expect(page.getByText('Đoạn đã đọc')).toBeVisible()
  await expect(page.getByText('Tỉ lệ đúng')).toBeVisible()
  await expect(page.getByText('Thuật ngữ đã tra')).toBeVisible()
  await expect(page.getByText('Đoạn chưa nắm')).toBeVisible()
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
