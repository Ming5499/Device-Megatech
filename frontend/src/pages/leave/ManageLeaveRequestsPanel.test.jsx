import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ManageLeaveRequestsPanel from './ManageLeaveRequestsPanel';

vi.mock('../../api/leaveRequests', () => ({
  getLeaveRequests: vi.fn(),
  reviewLeaveRequest: vi.fn(),
}));
vi.mock('../../api/departments', () => ({ getDepartments: vi.fn() }));

import { getLeaveRequests, reviewLeaveRequest } from '../../api/leaveRequests';
import { getDepartments } from '../../api/departments';

describe('ManageLeaveRequestsPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    getDepartments.mockResolvedValue([{ id: 'd1', name: 'IT' }]);
    getLeaveRequests.mockResolvedValue([
      { id: 'r1', employee: { id: 'e1', full_name: 'Hoàng Văn Em' }, department: 'IT', leave_type: { id: 't1', name: 'Nghỉ ốm' }, date_from: '2026-07-28', date_to: '2026-07-29', status: 'pending' },
    ]);
  });

  it('renders pending requests with Xác thực/Từ chối actions', async () => {
    render(<ManageLeaveRequestsPanel />);
    expect(await screen.findByText('Hoàng Văn Em')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Xác thực' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Từ chối' })).toBeInTheDocument();
  });

  it('calls reviewLeaveRequest when Xác thực is clicked', async () => {
    reviewLeaveRequest.mockResolvedValue({ id: 'r1', status: 'approved' });
    render(<ManageLeaveRequestsPanel />);
    await screen.findByText('Hoàng Văn Em');

    fireEvent.click(screen.getByRole('button', { name: 'Xác thực' }));

    await waitFor(() => expect(reviewLeaveRequest).toHaveBeenCalledWith('r1', 'approved'));
  });

  it('defaults the status filter to Cần phê duyệt (pending)', async () => {
    render(<ManageLeaveRequestsPanel />);
    await screen.findByText('Hoàng Văn Em');
    expect(getLeaveRequests).toHaveBeenCalledWith(expect.objectContaining({ status: 'pending' }));
  });

  it('calls reviewLeaveRequest when Từ chối is clicked', async () => {
    reviewLeaveRequest.mockResolvedValue({ id: 'r1', status: 'rejected' });
    render(<ManageLeaveRequestsPanel />);
    await screen.findByText('Hoàng Văn Em');

    fireEvent.click(screen.getByRole('button', { name: 'Từ chối' }));

    await waitFor(() => expect(reviewLeaveRequest).toHaveBeenCalledWith('r1', 'rejected'));
  });

  it('hides Xác thực/Từ chối actions for already-reviewed rows', async () => {
    getLeaveRequests.mockResolvedValue([
      { id: 'r2', employee: { id: 'e2', full_name: 'Nguyễn Thị Hai' }, department: 'IT', leave_type: { id: 't1', name: 'Nghỉ ốm' }, date_from: '2026-07-28', date_to: '2026-07-29', status: 'approved' },
    ]);
    render(<ManageLeaveRequestsPanel />);
    await screen.findByText('Nguyễn Thị Hai');

    expect(screen.queryByRole('button', { name: 'Xác thực' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Từ chối' })).not.toBeInTheDocument();
  });
});
