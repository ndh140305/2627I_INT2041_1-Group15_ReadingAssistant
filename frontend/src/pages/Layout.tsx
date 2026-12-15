import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'

import { useAuth } from '../auth/context'

function Icon({ d }: { d: string }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d={d} />
    </svg>
  )
}

export default function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()

  const title = location.pathname.startsWith('/dashboard')
    ? 'Tiến độ'
    : location.pathname.startsWith('/profile')
      ? 'Hồ sơ'
      : location.pathname.startsWith('/documents')
        ? 'Tiến trình'
        : 'Thư viện'

  async function handleLogout() {
    await logout()
    navigate('/login')
  }

  const name = user?.display_name || user?.email || 'Khách'
  const initials = name
    .split(' ')
    .map((part) => part[0])
    .slice(-2)
    .join('')
    .toUpperCase()

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">L</span> Lectio
        </div>
        <nav className="nav">
          <div className="nav-label">Không gian đọc</div>
          <NavLink to="/library" className="nav-item">
            <Icon d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z M19 19H6a2 2 0 0 1 0-4h13" />
            Thư viện
          </NavLink>
          <NavLink to="/dashboard" className="nav-item">
            <Icon d="M3 3h7v9H3z M14 3h7v5h-7z M14 12h7v9h-7z M3 16h7v5H3z" />
            Tiến độ
          </NavLink>
          <NavLink to="/profile" className="nav-item">
            <Icon d="M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M4 21c0-4 3.6-7 8-7s8 3 8 7" />
            Hồ sơ
          </NavLink>
        </nav>
        <div className="sidebar-foot">
          <button className="user-chip" onClick={handleLogout} title="Đăng xuất">
            <span className="avatar">{initials || '?'}</span>
            <span>
              <span className="name">{name}</span>
              <br />
              <span className="role">{user?.role || ''}</span>
            </span>
          </button>
        </div>
      </aside>

      <div className="main">
        <header className="topbar">
          <div className="page-title">{title}</div>
          <div className="spacer" />
          <input type="search" placeholder="Tìm tài liệu…" aria-label="Tìm tài liệu" />
        </header>
        <div className="content">
          <Outlet />
        </div>
      </div>
    </div>
  )
}
