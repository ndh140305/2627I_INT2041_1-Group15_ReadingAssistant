import { NavLink, Outlet, useNavigate } from 'react-router-dom'

import { useAuth } from '../auth/context'

export default function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  async function handleLogout() {
    await logout()
    navigate('/login')
  }

  return (
    <div>
      <header className="topbar">
        <span className="brand">Trợ lý đọc hiểu</span>
        <nav>
          <NavLink to="/library">Thư viện</NavLink>
          <NavLink to="/dashboard">Dashboard</NavLink>
          <NavLink to="/profile">Hồ sơ</NavLink>
          {user && <span className="muted">{user.display_name || user.email}</span>}
          <button className="btn" onClick={handleLogout}>
            Đăng xuất
          </button>
        </nav>
      </header>
      <Outlet />
    </div>
  )
}
