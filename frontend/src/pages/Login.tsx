import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate } from 'react-router-dom'
import { z } from 'zod'
import { useAuth } from '../auth/AuthProvider'

const schema = z.object({
  email: z.string().email('Email không hợp lệ'),
  password: z.string().min(1, 'Nhập mật khẩu'),
})

type FormData = z.infer<typeof schema>

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<FormData>({
    resolver: zodResolver(schema),
  })
  const submit = async (values: FormData) => {
    setError('')
    try {
      await login(values.email, values.password)
      navigate('/library')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Đăng nhập thất bại')
    }
  }
  return (
    <main className="auth-layout">
      <form className="card auth-card" onSubmit={handleSubmit(submit)}>
        <h1>Đăng nhập</h1>
        <label>Email<input type="email" {...register('email')} /></label>
        {errors.email && <small className="error">{errors.email.message}</small>}
        <label>Mật khẩu<input type="password" {...register('password')} /></label>
        {errors.password && <small className="error">{errors.password.message}</small>}
        {error && <div className="error-box">{error}</div>}
        <button type="submit" disabled={isSubmitting}>{isSubmitting ? 'Đang đăng nhập…' : 'Đăng nhập'}</button>
        <p><Link to="/register">Chưa có tài khoản?</Link></p>
      </form>
    </main>
  )
}
