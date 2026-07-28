import { useState } from 'react';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import { LayoutDashboard, CalendarDays, ClipboardList, CalendarClock, Users, Building2, Cpu, FileSpreadsheet, Settings as SettingsIcon, LogOut, Menu } from 'lucide-react';
import SidebarNav from '../navigation/SidebarNav';
import { useAuthStore } from '../../store/authStore';
import { logout as logoutApi } from '../../api/auth';

const NAV_ITEMS = [
  { id: '/dashboard', label: 'Tổng quan', icon: LayoutDashboard },
  { id: '/calendar', label: 'Lịch chấm công', icon: CalendarDays },
  { id: '/attendance', label: 'Chấm công', icon: ClipboardList },
  { id: '/leave', label: 'Nghỉ phép', icon: CalendarClock },
  { id: '/employees', label: 'Nhân viên', icon: Users },
  { id: '/organization', label: 'Ca, PB & Cơ sở', icon: Building2 },
  { id: '/devices', label: 'Thiết bị', icon: Cpu },
  { id: '/reports', label: 'Báo cáo', icon: FileSpreadsheet },
  { id: '/settings', label: 'Cài đặt', icon: SettingsIcon },
];

function AppShell() {
  const location = useLocation();
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const logoutStore = useAuthStore((s) => s.logout);
  const [drawerOpen, setDrawerOpen] = useState(false);

  async function handleLogout() {
    try {
      await logoutApi();
    } finally {
      logoutStore();
      navigate('/login');
    }
  }

  function handleSelect(id) {
    navigate(id);
    setDrawerOpen(false);
  }

  const userLine = user ? `${user.full_name} · ${user.role}` : '';

  return (
    <div className="flex h-screen bg-surface-app">
      <div className="hidden lg:flex">
        <SidebarNav items={NAV_ITEMS} activeId={location.pathname} onSelect={handleSelect} userLine={userLine} />
      </div>

      {drawerOpen && (
        <div
          data-testid="mobile-nav-backdrop"
          className="fixed inset-0 bg-black/40 z-40 lg:hidden"
          onClick={() => setDrawerOpen(false)}
        />
      )}
      {drawerOpen && (
        <div className="fixed inset-y-0 left-0 z-50 lg:hidden">
          <SidebarNav items={NAV_ITEMS} activeId={location.pathname} onSelect={handleSelect} userLine={userLine} />
        </div>
      )}

      <div className="flex-1 flex flex-col overflow-hidden min-w-0">
        <div className="flex items-center justify-between px-4 py-3 lg:justify-end lg:px-8 lg:py-4 border-b border-line bg-white">
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            aria-label="Mở menu điều hướng"
            className="lg:hidden flex items-center justify-center w-9 h-9 rounded-md text-ink-600 hover:bg-surface-app"
          >
            <Menu size={20} />
          </button>
          <div className="font-bold text-sm font-display lg:hidden">FUWA</div>
          <button type="button" onClick={handleLogout} className="flex items-center gap-1.5 text-[13px] font-semibold text-ink-600 hover:text-danger">
            <LogOut size={16} />
            <span className="hidden sm:inline">Đăng xuất</span>
          </button>
        </div>
        <div className="flex-1 overflow-y-auto px-4 py-5 md:px-6 md:py-6 lg:px-8 lg:py-7 max-w-content">
          <Outlet />
        </div>
      </div>
    </div>
  );
}

export default AppShell;
