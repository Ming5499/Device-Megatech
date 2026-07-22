import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Dashboard from './Dashboard';

vi.mock('../api/dashboard', () => ({
  getDashboardSummary: vi.fn(),
}));

import { getDashboardSummary } from '../api/dashboard';

const SAMPLE = {
  date: '2026-07-22',
  stats: { total_employees: 42, on_time: 31, late: 9, remote: 3, absent: 2 },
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
});
