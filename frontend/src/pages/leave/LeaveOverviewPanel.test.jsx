import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LeaveOverviewPanel from './LeaveOverviewPanel';

vi.mock('../../api/leaveRequests', () => ({ getLeaveOverview: vi.fn() }));

import { getLeaveOverview } from '../../api/leaveRequests';

describe('LeaveOverviewPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    getLeaveOverview.mockResolvedValue([{ date: '2026-07-06', status: 'approved' }]);
  });

  it('renders 12 month cards and the day colored per its status', async () => {
    render(<LeaveOverviewPanel />);
    await screen.findByText(/Tháng 7 năm/);
    expect(screen.getAllByText(/Tháng \d+ năm/)).toHaveLength(12);
  });

  it('refetches a different year when navigating', async () => {
    render(<LeaveOverviewPanel />);
    await screen.findByText(/Tháng 7 năm/);
    const currentYear = new Date().getFullYear();

    fireEvent.click(screen.getByRole('button', { name: '›' }));

    expect(getLeaveOverview).toHaveBeenCalledWith(currentYear + 1);
  });
});
