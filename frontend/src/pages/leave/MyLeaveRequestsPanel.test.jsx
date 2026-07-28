import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import MyLeaveRequestsPanel from './MyLeaveRequestsPanel';

vi.mock('../../api/leaveRequests', () => ({
  getLeaveRequests: vi.fn(),
  createLeaveRequest: vi.fn(),
}));
vi.mock('../../api/leaveTypes', () => ({ getLeaveTypes: vi.fn() }));
vi.mock('../../api/employees', () => ({ getEmployees: vi.fn() }));
vi.mock('../../store/authStore', () => ({ useAuthStore: vi.fn() }));

import { getLeaveRequests, createLeaveRequest } from '../../api/leaveRequests';
import { getLeaveTypes } from '../../api/leaveTypes';
import { getEmployees } from '../../api/employees';
import { useAuthStore } from '../../store/authStore';

function mockUser(role) {
  useAuthStore.mockImplementation((selector) => selector({ user: { id: 'e1', full_name: 'NV Test', role } }));
}

describe('MyLeaveRequestsPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUser('EMPLOYEE');
    getLeaveTypes.mockResolvedValue([{ id: 't1', name: 'Nghỉ ốm', color: '#DC2626', requires_allocation: false }]);
    getEmployees.mockResolvedValue({ employees: [], meta: { total: 0, page: 1, per_page: 200 } });
    getLeaveRequests.mockResolvedValue([
      { id: 'r1', leave_type: { id: 't1', name: 'Nghỉ ốm' }, date_from: '2026-04-15', date_to: '2026-04-15', days_count: 1, status: 'pending' },
    ]);
  });

  it('renders own requests', async () => {
    render(<MyLeaveRequestsPanel />);
    expect(await screen.findByText('Nghỉ ốm')).toBeInTheDocument();
    expect(screen.getByText('Chờ duyệt')).toBeInTheDocument();
  });

  it('submits a new full-day request without an employee selector (EMPLOYEE role)', async () => {
    createLeaveRequest.mockResolvedValue({ id: 'r2', status: 'pending' });
    render(<MyLeaveRequestsPanel />);
    await screen.findByText('Nghỉ ốm');

    fireEvent.click(screen.getByRole('button', { name: '+ Tạo đơn nghỉ phép' }));
    expect(screen.queryByLabelText('Nhân viên')).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Loại ngày nghỉ'), { target: { value: 't1' } });
    fireEvent.change(screen.getByLabelText('Ngày bắt đầu'), { target: { value: '2026-04-20' } });
    fireEvent.change(screen.getByLabelText('Ngày kết thúc'), { target: { value: '2026-04-20' } });
    fireEvent.click(screen.getByRole('button', { name: 'Gửi đơn' }));

    await waitFor(() =>
      expect(createLeaveRequest).toHaveBeenCalledWith(
        expect.objectContaining({ employee_id: undefined, leave_type_id: 't1', date_from: '2026-04-20', date_to: '2026-04-20' })
      )
    );
  });

  it('shows the half-day selector only when start and end date are the same', async () => {
    render(<MyLeaveRequestsPanel />);
    await screen.findByText('Nghỉ ốm');
    fireEvent.click(screen.getByRole('button', { name: '+ Tạo đơn nghỉ phép' }));

    fireEvent.change(screen.getByLabelText('Ngày bắt đầu'), { target: { value: '2026-04-20' } });
    fireEvent.change(screen.getByLabelText('Ngày kết thúc'), { target: { value: '2026-04-21' } });
    expect(screen.queryByLabelText('Buổi')).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Ngày kết thúc'), { target: { value: '2026-04-20' } });
    expect(screen.getByLabelText('Buổi')).toBeInTheDocument();
  });

  it('shows the employee selector for HR/DIRECTOR role and submits the chosen employee_id', async () => {
    mockUser('HR');
    getEmployees.mockResolvedValue({
      employees: [{ id: 'e2', full_name: 'NV Two' }],
      meta: { total: 1, page: 1, per_page: 200 },
    });
    createLeaveRequest.mockResolvedValue({ id: 'r3', status: 'pending' });

    render(<MyLeaveRequestsPanel />);
    await screen.findByText('Nghỉ ốm');

    fireEvent.click(screen.getByRole('button', { name: '+ Tạo đơn nghỉ phép' }));
    expect(screen.getByLabelText('Nhân viên')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Nhân viên'), { target: { value: 'e2' } });
    fireEvent.change(screen.getByLabelText('Loại ngày nghỉ'), { target: { value: 't1' } });
    fireEvent.change(screen.getByLabelText('Ngày bắt đầu'), { target: { value: '2026-04-20' } });
    fireEvent.change(screen.getByLabelText('Ngày kết thúc'), { target: { value: '2026-04-20' } });
    fireEvent.click(screen.getByRole('button', { name: 'Gửi đơn' }));

    await waitFor(() =>
      expect(createLeaveRequest).toHaveBeenCalledWith(
        expect.objectContaining({ employee_id: 'e2', leave_type_id: 't1', date_from: '2026-04-20', date_to: '2026-04-20' })
      )
    );
  });
});
