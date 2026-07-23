import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import { LayoutDashboard, CalendarDays, ClipboardList, Users, Building2, Cpu, FileSpreadsheet, Settings as SettingsIcon, LogOut } from 'lucide-react';
import SidebarNav from '../navigation/SidebarNav';
import { useAuthStore } from '../../store/authStore';
import { logout as logoutApi } from '../../api/auth';

const NAV_ITEMS = [
  { id: '/dashboard', label: 'Tổng quan', icon: LayoutDashboard },
  { id: '/calendar', label: 'Lịch chấm công', icon: CalendarDays },
  { id: '/attendance', label: 'Chấm công', icon: ClipboardList },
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

  async function handleLogout() {
    try {
      await logoutApi();
    } finally {
      logoutStore();
      navigate('/login');
    }
  }

  return (
    <div className="flex h-screen bg-surface-app">
      <SidebarNav
        items={NAV_ITEMS}
        activeId={location.pathname}
        onSelect={(id) => navigate(id)}
        userLine={user ? `${user.full_name} · ${user.role}` : ''}
      />
      <div className="flex-1 flex flex-col overflow-hidden">
        <div className="flex justify-end px-8 py-4 border-b border-line bg-white">
          <button type="button" onClick={handleLogout} className="flex items-center gap-1.5 text-[13px] font-semibold text-ink-600 hover:text-danger">
            <LogOut size={16} />
            Đăng xuất
          </button>
        </div>
        <div className="flex-1 overflow-y-auto px-8 py-7 max-w-content">
          <Outlet />
        </div>
      </div>
    </div>
  );
}

export default AppShell;
