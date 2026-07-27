import { render, screen, fireEvent } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router-dom';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Dashboard from './Dashboard';

vi.mock('../api/dashboard', () => ({
  getDashboardSummary: vi.fn(),
}));

import { getDashboardSummary } from '../api/dashboard';

const SAMPLE = {
  date: '2026-07-22',
  stats: { total_employees: 42, on_time: 31, late: 9, remote: 3, absent: 2, late_no_checkin: 0, pending_review_count: 0 },
  recent_checkins: [
    { employee_id: 'e1', full_name: 'Nguyen Van A', department: 'IT', check_in_time: '2026-07-22T08:20:00+07:00', status: 'on_time', type: 'onsite' },
  ],
  shifts_today: [{ name: 'Ca hành chính', start: '08:30', end: '17:30', count: 40 }],
  by_department: [{ department: 'IT', count: 10 }],
};

// Dashboard uses useNavigate() (for the pending-review banner) so it must be rendered
// inside a Router context, matching the pattern already used by Login.test.jsx/AppShell.test.jsx.
function renderDashboard(extraRoutes = []) {
  const router = createMemoryRouter(
    [
      { path: '/dashboard', element: <Dashboard /> },
      ...extraRoutes,
    ],
    { initialEntries: ['/dashboard'] }
  );
  return render(<RouterProvider router={router} />);
}

describe('Dashboard', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders KPI stats and today's check-ins after loading", async () => {
    getDashboardSummary.mockResolvedValue(SAMPLE);
    renderDashboard();
    expect(await screen.findByText('42')).toBeInTheDocument();
    expect(screen.getByText('Nguyen Van A')).toBeInTheDocument();
    expect(screen.getByText('Đúng giờ')).toBeInTheDocument();
  });

  it('shows the error message when the request fails', async () => {
    getDashboardSummary.mockRejectedValue({ response: { data: { error: { message: 'Lỗi tải dashboard' } } } });
    renderDashboard();
    expect(await screen.findByText('Lỗi tải dashboard')).toBeInTheDocument();
  });

  it('shows the late-no-checkin banner when count is greater than 0', async () => {
    getDashboardSummary.mockResolvedValue({ ...SAMPLE, stats: { ...SAMPLE.stats, late_no_checkin: 3 } });
    renderDashboard();
    expect(await screen.findByText(/3 nhân viên chưa chấm công quá 30 phút vào ca/)).toBeInTheDocument();
  });

  it('does not show the late-no-checkin banner when count is 0', async () => {
    getDashboardSummary.mockResolvedValue({ ...SAMPLE, stats: { ...SAMPLE.stats, late_no_checkin: 0 } });
    renderDashboard();
    await screen.findByText('42');
    expect(screen.queryByText(/chưa chấm công quá 30 phút/)).not.toBeInTheDocument();
  });

  it('shows a pending-review banner when pending_review_count is greater than 0', async () => {
    getDashboardSummary.mockResolvedValue({ ...SAMPLE, stats: { ...SAMPLE.stats, pending_review_count: 3 } });
    renderDashboard();
    expect(await screen.findByText(/3 chấm công remote đang chờ duyệt/)).toBeInTheDocument();
  });

  it('does not show the pending-review banner when count is 0', async () => {
    getDashboardSummary.mockResolvedValue(SAMPLE);
    renderDashboard();
    await screen.findByText('42');
    expect(screen.queryByText(/chờ duyệt/)).not.toBeInTheDocument();
  });

  it('navigates to /attendance (via router, not a full-page reload) when the pending-review banner is clicked', async () => {
    // Regression: this banner used to be a raw <a href="/attendance">, which drops the
    // in-memory-only auth token (see authStore.js -- no persist) via a full page navigation,
    // effectively logging the user out. It must use useNavigate()/client-side routing instead.
    getDashboardSummary.mockResolvedValue({ ...SAMPLE, stats: { ...SAMPLE.stats, pending_review_count: 2 } });
    renderDashboard([{ path: '/attendance', element: <div>Trang chấm công</div> }]);

    const banner = await screen.findByText(/2 chấm công remote đang chờ duyệt/);
    expect(banner.closest('a')).not.toBeInTheDocument();
    fireEvent.click(banner);

    expect(await screen.findByText('Trang chấm công')).toBeInTheDocument();
  });
});
