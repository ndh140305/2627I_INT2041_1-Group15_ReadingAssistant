import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate } from 'react-router-dom'
import { z } from 'zod'
import { useAuth } from '../auth/AuthProvider'

const schema = z.object({
  displayName: z.string().max(120).optional(),
  email: z.string().email('Email không hợp lệ'),
  password: z.string().min(8, 'Mật khẩu tối thiểu 8 ký tự'),
})

type FormData = z.infer<typeof schema>

export default function Register() {
  const { register: registerAccount, login } = useAuth()
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<FormData>({
    resolver: zodResolver(schema),
  })
  const submit = async (values: FormData) => {
    setError('')
    try {
      await registerAccount(values.email, values.password, values.displayName)
      await login(values.email, values.password)
      navigate('/library')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Tạo tài khoản thất bại')
    }
  }
  return (
    <main className="auth-layout">
      <form className="card auth-card" onSubmit={handleSubmit(submit)}>
        <h1>Tạo tài khoản</h1>
        <label>Tên hiển thị (tuỳ chọn)<input {...register('displayName')} /></label>
        <label>Email<input type="email" {...register('email')} /></label>
        {errors.email && <small className="error">{errors.email.message}</small>}
        <label>Mật khẩu<input type="password" {...register('password')} /></label>
        {errors.password && <small className="error">{errors.password.message}</small>}
        {error && <div className="error-box">{error}</div>}
        <button type="submit" disabled={isSubmitting}>{isSubmitting ? 'Đang tạo tài khoản…' : 'Tạo tài khoản'}</button>
        <p><Link to="/login">Đã có tài khoản?</Link></p>
      </form>
    </main>
  )
}
