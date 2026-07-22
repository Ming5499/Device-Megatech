import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import AttendanceDaily from './AttendanceDaily';

vi.mock('../api/attendance', () => ({
  getDailyAttendance: vi.fn(),
  postManualAttendance: vi.fn(),
}));
vi.mock('../api/departments', () => ({ getDepartments: vi.fn() }));
vi.mock('../api/shifts', () => ({ getShifts: vi.fn() }));
vi.mock('../api/employees', () => ({ getEmployees: vi.fn() }));

import { getDailyAttendance, postManualAttendance } from '../api/attendance';
import { getDepartments } from '../api/departments';
import { getShifts } from '../api/shifts';
import { getEmployees } from '../api/employees';

describe('AttendanceDaily', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    getDepartments.mockResolvedValue([]);
    getShifts.mockResolvedValue([{ id: 's1', name: 'Ca sáng' }]);
    getEmployees.mockResolvedValue({ employees: [{ id: 'e1', full_name: 'Nguyen Van A' }], meta: { total: 1, page: 1, per_page: 200 } });
    getDailyAttendance.mockResolvedValue({
      rows: [
        { id: 'r1', employee: { id: 'e1', full_name: 'Nguyen Van A', department: 'IT' }, shift: { name: 'Ca sáng', start_time: '08:00' }, date: '2026-07-22', check_in_time: '2026-07-22T01:10:00+00:00', check_out_time: null, status: 'incomplete', type: 'onsite' },
      ],
      meta: { total: 1, page: 1, per_page: 50 },
    });
  });

  it('renders the daily attendance table', async () => {
    render(<AttendanceDaily />);
    expect(await screen.findByText('Nguyen Van A')).toBeInTheDocument();
  });

  it('submits the manual-entry form', async () => {
    postManualAttendance.mockResolvedValue({ id: 'new', status: 'incomplete', type: 'manual' });
    render(<AttendanceDaily />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByRole('button', { name: '+ Tạo thủ công' }));
    fireEvent.change(screen.getByLabelText('Nhân viên'), { target: { value: 'e1' } });
    // 'Ca làm' and 'Ngày' each match two elements once the modal is open: the
    // filter bar's field (still mounted behind the modal) and the modal form's
    // own field. getByLabelText throws on multiple matches, so target index 1 —
    // the modal's field, which renders after the filter bar in DOM order.
    fireEvent.change(screen.getAllByLabelText('Ca làm')[1], { target: { value: 's1' } });
    fireEvent.change(screen.getAllByLabelText('Ngày')[1], { target: { value: '2026-07-22' } });
    fireEvent.click(screen.getByRole('button', { name: 'Lưu' }));

    await waitFor(() => {
      expect(postManualAttendance).toHaveBeenCalledWith(
        expect.objectContaining({ employee_id: 'e1', shift_id: 's1', date: '2026-07-22' })
      );
    });
  });
});
