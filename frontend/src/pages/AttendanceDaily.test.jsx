import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import AttendanceDaily from './AttendanceDaily';

vi.mock('../api/attendance', () => ({
  getDailyAttendance: vi.fn(),
  postManualAttendance: vi.fn(),
  getAttendanceDetail: vi.fn(),
  patchAttendanceRecord: vi.fn(),
  patchAttendanceReview: vi.fn(),
}));
vi.mock('../api/departments', () => ({ getDepartments: vi.fn() }));
vi.mock('../api/shifts', () => ({ getShifts: vi.fn() }));
vi.mock('../api/employees', () => ({ getEmployees: vi.fn() }));

import { getDailyAttendance, postManualAttendance, getAttendanceDetail, patchAttendanceRecord, patchAttendanceReview } from '../api/attendance';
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
        { id: null, employee: { id: 'e2', full_name: 'Vang Mat B', department: 'IT' }, shift: { name: 'Ca sáng', start_time: '08:00' }, date: '2026-07-22', check_in_time: null, check_out_time: null, status: 'absent', type: null },
      ],
      meta: { total: 2, page: 1, per_page: 50 },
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

  it('opens the detail modal when a row with a real record id is clicked', async () => {
    getAttendanceDetail.mockResolvedValue({
      id: 'r1', employee: { id: 'e1', full_name: 'Nguyen Van A' }, shift: { name: 'Ca sáng', start_time: '08:00', end_time: '17:00' },
      date: '2026-07-22', check_in_time: '2026-07-22T01:10:00+00:00', check_out_time: null, status: 'incomplete', type: 'onsite', device: null, note: '', location: null,
    });
    render(<AttendanceDaily />);
    await screen.findByText('Nguyen Van A');
    fireEvent.click(screen.getByText('Nguyen Van A'));
    expect(await screen.findByText('Chi tiết chấm công')).toBeInTheDocument();
    expect(getAttendanceDetail).toHaveBeenCalledWith('r1');
  });

  it('does not open the detail modal for a synthesized absent row (no record id)', async () => {
    render(<AttendanceDaily />);
    await screen.findByText('Vang Mat B');
    fireEvent.click(screen.getByText('Vang Mat B'));
    expect(getAttendanceDetail).not.toHaveBeenCalled();
    expect(screen.queryByText('Chi tiết chấm công')).not.toBeInTheDocument();
  });

  it('shows a review-status badge for remote rows and calls patchAttendanceReview on approve', async () => {
    getDailyAttendance.mockResolvedValue({
      rows: [
        { id: 'r3', employee: { id: 'e3', full_name: 'Remote Emp', department: 'IT' }, shift: { name: 'Ca sáng', start_time: '08:00' }, date: '2026-07-22', check_in_time: '2026-07-22T01:10:00+00:00', check_out_time: null, status: 'incomplete', type: 'remote', review_status: 'pending' },
      ],
      meta: { total: 1, page: 1, per_page: 50 },
    });
    getAttendanceDetail.mockResolvedValue({
      id: 'r3', employee: { id: 'e3', full_name: 'Remote Emp' }, shift: { name: 'Ca sáng', start_time: '08:00', end_time: '17:00' },
      date: '2026-07-22', check_in_time: '2026-07-22T01:10:00+00:00', check_out_time: null, status: 'incomplete', type: 'remote',
      device: null, note: '', location: null, review_status: 'pending', check_in_photo_url: null, check_out_photo_url: null,
    });
    patchAttendanceReview.mockResolvedValue({ review_status: 'approved' });

    render(<AttendanceDaily />);
    expect(await screen.findByText('Chờ duyệt')).toBeInTheDocument();

    fireEvent.click(screen.getByText('Remote Emp'));
    fireEvent.click(await screen.findByRole('button', { name: 'Duyệt' }));

    await waitFor(() => expect(patchAttendanceReview).toHaveBeenCalledWith('r3', 'approved'));
  });

  it('shows an error message instead of crashing when patchAttendanceReview fails', async () => {
    getDailyAttendance.mockResolvedValue({
      rows: [
        { id: 'r4', employee: { id: 'e4', full_name: 'Remote Emp2', department: 'IT' }, shift: { name: 'Ca sáng', start_time: '08:00' }, date: '2026-07-22', check_in_time: '2026-07-22T01:10:00+00:00', check_out_time: null, status: 'incomplete', type: 'remote', review_status: 'pending' },
      ],
      meta: { total: 1, page: 1, per_page: 50 },
    });
    getAttendanceDetail.mockResolvedValue({
      id: 'r4', employee: { id: 'e4', full_name: 'Remote Emp2' }, shift: { name: 'Ca sáng', start_time: '08:00', end_time: '17:00' },
      date: '2026-07-22', check_in_time: '2026-07-22T01:10:00+00:00', check_out_time: null, status: 'incomplete', type: 'remote',
      device: null, note: '', location: null, review_status: 'pending', check_in_photo_url: null, check_out_photo_url: null,
    });
    patchAttendanceReview.mockRejectedValue({
      response: { data: { error: { message: 'Không cập nhật được' } } },
    });

    render(<AttendanceDaily />);
    fireEvent.click(await screen.findByText('Remote Emp2'));
    fireEvent.click(await screen.findByRole('button', { name: 'Duyệt' }));

    expect(await screen.findByText('Không cập nhật được')).toBeInTheDocument();
  });
});
