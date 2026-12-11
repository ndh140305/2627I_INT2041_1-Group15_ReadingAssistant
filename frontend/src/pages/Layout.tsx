import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../auth/AuthProvider'

export default function Layout() {
  const { user, logout } = useAuth()
  return (
    <div className="shell">
      <header className="topbar">
        <strong>Reading Assistant</strong>
        <nav>
          <NavLink to="/library">Thư viện</NavLink>
        </nav>
        <div className="topbar-user">
          <span>{user?.display_name || user?.email}</span>
          <button type="button" onClick={() => void logout()}>Đăng xuất</button>
        </div>
      </header>
      <main className="content"><Outlet /></main>
    </div>
  )
}
