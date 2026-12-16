import type { ReactNode } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'

import { useAuth } from './auth/context'
import Dashboard from './pages/Dashboard'
import Layout from './pages/Layout'
import Library from './pages/Library'
import Login from './pages/Login'
import Profile from './pages/Profile'
import Reader from './pages/Reader'
import Register from './pages/Register'
import SessionDetail from './pages/SessionDetail'
import UploadStatus from './pages/UploadStatus'

function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) {
    return <p className="page muted">Đang kiểm tra đăng nhập…</p>
  }
  if (!user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }
  return <>{children}</>
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route
        element={
          <RequireAuth>
            <Layout />
          </RequireAuth>
        }
      >
        <Route path="/library" element={<Library />} />
        <Route path="/documents/:id/status" element={<UploadStatus />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/sessions/:id" element={<SessionDetail />} />
        <Route path="/profile" element={<Profile />} />
      </Route>
      <Route
        path="/documents/:id/read"
        element={
          <RequireAuth>
            <Reader />
          </RequireAuth>
        }
      />
      <Route path="/" element={<Navigate to="/library" replace />} />
      <Route path="*" element={<Navigate to="/library" replace />} />
    </Routes>
  )
}

