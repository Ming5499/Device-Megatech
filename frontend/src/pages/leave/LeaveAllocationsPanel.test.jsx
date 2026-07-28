import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LeaveAllocationsPanel from './LeaveAllocationsPanel';

vi.mock('../../api/leaveAllocations', () => ({
  getLeaveBalance: vi.fn(),
  createLeaveAllocations: vi.fn(),
  exportLeaveBalance: vi.fn(),
}));
vi.mock('../../api/leaveTypes', () => ({ getLeaveTypes: vi.fn() }));
vi.mock('../../api/employees', () => ({ getEmployees: vi.fn() }));
vi.mock('../../api/departments', () => ({ getDepartments: vi.fn() }));

import { getLeaveBalance, createLeaveAllocations, exportLeaveBalance } from '../../api/leaveAllocations';
import { getLeaveTypes } from '../../api/leaveTypes';
import { getEmployees } from '../../api/employees';
import { getDepartments } from '../../api/departments';

describe('LeaveAllocationsPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    getLeaveTypes.mockResolvedValue([{ id: 't1', name: 'Nghỉ phép năm' }]);
    getEmployees.mockResolvedValue({
      employees: [{ id: 'e1', full_name: 'NV Một', department: { id: 'd1', name: 'IT' } }],
      meta: { total: 1, page: 1, per_page: 200 },
    });
    getDepartments.mockResolvedValue([{ id: 'd1', name: 'IT' }]);
    getLeaveBalance.mockResolvedValue([
      { employee: { id: 'e1', full_name: 'NV Một' }, leave_type: { id: 't1', name: 'Nghỉ phép năm' }, days_granted: 12, days_used: 2, days_remaining: 10 },
    ]);
  });

  it('renders the balance table', async () => {
    render(<LeaveAllocationsPanel />);
    expect(await screen.findByText('NV Một')).toBeInTheDocument();
    expect(screen.getByText('10 ngày')).toBeInTheDocument();
  });

  it('grants an allocation to a single employee', async () => {
    createLeaveAllocations.mockResolvedValue([{ id: 'a1' }]);
    render(<LeaveAllocationsPanel />);
    await screen.findByText('NV Một');

    fireEvent.click(screen.getByRole('button', { name: '+ Cấp ngày nghỉ' }));
    fireEvent.change(screen.getByLabelText('Nhân viên'), { target: { value: 'e1' } });
    fireEvent.change(screen.getByLabelText('Loại ngày nghỉ'), { target: { value: 't1' } });
    fireEvent.change(screen.getByLabelText('Số ngày cấp'), { target: { value: '12' } });
    fireEvent.change(screen.getByLabelText('Hiệu lực từ'), { target: { value: '2026-01-01' } });
    fireEvent.change(screen.getByLabelText('Hiệu lực đến'), { target: { value: '2026-12-31' } });
    fireEvent.click(screen.getByRole('button', { name: 'Cấp' }));

    await waitFor(() =>
      expect(createLeaveAllocations).toHaveBeenCalledWith(
        expect.objectContaining({ employee_ids: ['e1'], leave_type_id: 't1', days_granted: 12 })
      )
    );
  });

  it('exports the balance to Excel', async () => {
    render(<LeaveAllocationsPanel />);
    await screen.findByText('NV Một');

    fireEvent.click(screen.getByRole('button', { name: 'Xuất Excel' }));

    await waitFor(() => expect(exportLeaveBalance).toHaveBeenCalled());
  });
});
