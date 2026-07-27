import { render, screen } from '@testing-library/react';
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

describe('Dashboard', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders KPI stats and today's check-ins after loading", async () => {
    getDashboardSummary.mockResolvedValue(SAMPLE);
    render(<Dashboard />);
    expect(await screen.findByText('42')).toBeInTheDocument();
    expect(screen.getByText('Nguyen Van A')).toBeInTheDocument();
    expect(screen.getByText('Đúng giờ')).toBeInTheDocument();
  });

  it('shows the error message when the request fails', async () => {
    getDashboardSummary.mockRejectedValue({ response: { data: { error: { message: 'Lỗi tải dashboard' } } } });
    render(<Dashboard />);
    expect(await screen.findByText('Lỗi tải dashboard')).toBeInTheDocument();
  });

  it('shows the late-no-checkin banner when count is greater than 0', async () => {
    getDashboardSummary.mockResolvedValue({ ...SAMPLE, stats: { ...SAMPLE.stats, late_no_checkin: 3 } });
    render(<Dashboard />);
    expect(await screen.findByText(/3 nhân viên chưa chấm công quá 30 phút vào ca/)).toBeInTheDocument();
  });

  it('does not show the late-no-checkin banner when count is 0', async () => {
    getDashboardSummary.mockResolvedValue({ ...SAMPLE, stats: { ...SAMPLE.stats, late_no_checkin: 0 } });
    render(<Dashboard />);
    await screen.findByText('42');
    expect(screen.queryByText(/chưa chấm công quá 30 phút/)).not.toBeInTheDocument();
  });

  it('shows a pending-review banner when pending_review_count is greater than 0', async () => {
    getDashboardSummary.mockResolvedValue({ ...SAMPLE, stats: { ...SAMPLE.stats, pending_review_count: 3 } });
    render(<Dashboard />);
    expect(await screen.findByText(/3 chấm công remote đang chờ duyệt/)).toBeInTheDocument();
  });

  it('does not show the pending-review banner when count is 0', async () => {
    getDashboardSummary.mockResolvedValue(SAMPLE);
    render(<Dashboard />);
    await screen.findByText('42');
    expect(screen.queryByText(/chờ duyệt/)).not.toBeInTheDocument();
  });
});
