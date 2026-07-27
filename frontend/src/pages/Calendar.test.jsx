import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Calendar from './Calendar';

vi.mock('../api/attendance', () => ({
  getCalendar: vi.fn(),
  getAttendanceDetail: vi.fn(),
  patchAttendanceRecord: vi.fn(),
  patchAttendanceReview: vi.fn(),
}));
vi.mock('../api/departments', () => ({ getDepartments: vi.fn() }));
vi.mock('../api/shifts', () => ({ getShifts: vi.fn() }));
vi.mock('../api/employees', () => ({ getEmployees: vi.fn() }));

import { getCalendar, getAttendanceDetail, patchAttendanceRecord, patchAttendanceReview } from '../api/attendance';
import { getDepartments } from '../api/departments';
import { getShifts } from '../api/shifts';
import { getEmployees } from '../api/employees';

describe('Calendar', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    getDepartments.mockResolvedValue([]);
    getShifts.mockResolvedValue([]);
    getEmployees.mockResolvedValue({ employees: [], meta: { total: 0, page: 1, per_page: 200 } });
    getCalendar.mockResolvedValue({
      month: 7,
      year: 2026,
      working_days: [1, 2],
      employees: [
        { id: 'e1', full_name: 'Nguyen Van A', department: 'IT', shift: 'Ca sáng', calendar: { '2026-07-01': { id: 'r1', status: 'on_time' } } },
      ],
    });
  });

  it('renders the grid with employee rows and status codes', async () => {
    render(<Calendar />);
    expect(await screen.findByText('Nguyen Van A')).toBeInTheDocument();
    // NOTE: 'ĐG' matches both the always-rendered STATUS_META legend badge and the
    // data-driven grid cell badge. getByText throws on multiple matches, so this
    // asserts both are present (proves the grid cell renders the status code, not
    // just the legend) rather than the brief's single-match getByText.
    expect(screen.getAllByText('ĐG').length).toBe(2);
  });

  it('opens the detail modal and saves an edit', async () => {
    getAttendanceDetail.mockResolvedValue({
      id: 'r1', employee: { id: 'e1', full_name: 'Nguyen Van A' }, shift: { name: 'Ca sáng', start_time: '08:00', end_time: '17:00' },
      date: '2026-07-01', check_in_time: '2026-07-01T01:10:00+00:00', check_out_time: null, status: 'on_time', type: 'onsite', device: null, note: '',
    });
    patchAttendanceRecord.mockResolvedValue({ id: 'r1', status: 'on_time', note: 'Đi công tác' });

    render(<Calendar />);
    await screen.findByText('Nguyen Van A');
    // Index 1 is the grid cell badge (legend renders first in DOM order); the legend
    // badge has no click handler, so clicking it would not open the modal.
    fireEvent.click(screen.getAllByText('ĐG')[1]);

    expect(await screen.findByText('Chi tiết chấm công')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Ghi chú'), { target: { value: 'Đi công tác' } });
    fireEvent.click(screen.getByRole('button', { name: 'Lưu' }));

    await waitFor(() => {
      expect(patchAttendanceRecord).toHaveBeenCalledWith('r1', expect.objectContaining({ note: 'Đi công tác' }));
    });
  });

  it('does not corrupt check_in_time on a no-op time save (VN-timezone round-trip regression)', async () => {
    // check_in_time as stored/returned by the backend: UTC ISO string representing
    // 08:10 Vietnam-local time (UTC+7, no DST).
    const originalCheckIn = '2026-07-22T01:10:00+00:00';
    getAttendanceDetail.mockResolvedValue({
      id: 'r1', employee: { id: 'e1', full_name: 'Nguyen Van A' }, shift: { name: 'Ca sáng', start_time: '08:00', end_time: '17:00' },
      date: '2026-07-01', check_in_time: originalCheckIn, check_out_time: null, status: 'on_time', type: 'onsite', device: null, note: '',
    });
    patchAttendanceRecord.mockResolvedValue({ id: 'r1', status: 'on_time', note: 'Sửa lỗi chính tả' });

    render(<Calendar />);
    await screen.findByText('Nguyen Van A');
    fireEvent.click(screen.getAllByText('ĐG')[1]);

    expect(await screen.findByText('Chi tiết chấm công')).toBeInTheDocument();
    // Only change the note — the most common real-world edit — and leave the
    // datetime-local inputs untouched.
    fireEvent.change(screen.getByLabelText('Ghi chú'), { target: { value: 'Sửa lỗi chính tả' } });
    fireEvent.click(screen.getByRole('button', { name: 'Lưu' }));

    await waitFor(() => {
      expect(patchAttendanceRecord).toHaveBeenCalledWith('r1', expect.objectContaining({
        // Must equal the ORIGINAL instant, not shifted by +/-7 hours.
        check_in_time: new Date(originalCheckIn).toISOString(),
      }));
    });
  });

  it('approves a pending remote record via the Duyệt button (regression: onReview was previously unwired on this page)', async () => {
    getCalendar.mockResolvedValue({
      month: 7,
      year: 2026,
      working_days: [1],
      employees: [
        { id: 'e3', full_name: 'Remote Emp', department: 'IT', shift: 'Ca sáng', calendar: { '2026-07-01': { id: 'r3', status: 'incomplete' } } },
      ],
    });
    getAttendanceDetail.mockResolvedValue({
      id: 'r3', employee: { id: 'e3', full_name: 'Remote Emp' }, shift: { name: 'Ca sáng', start_time: '08:00', end_time: '17:00' },
      date: '2026-07-01', check_in_time: '2026-07-01T01:10:00+00:00', check_out_time: null, status: 'incomplete', type: 'remote',
      device: null, note: '', location: null, review_status: 'pending', check_in_photo_url: null, check_out_photo_url: null,
    });
    patchAttendanceReview.mockResolvedValue({ review_status: 'approved' });

    render(<Calendar />);
    await screen.findByText('Remote Emp');
    // Index 1 is the grid cell badge (legend renders first in DOM order).
    fireEvent.click(screen.getAllByText('!')[1]);

    expect(await screen.findByText('Chi tiết chấm công')).toBeInTheDocument();
    fireEvent.click(await screen.findByRole('button', { name: 'Duyệt' }));

    await waitFor(() => expect(patchAttendanceReview).toHaveBeenCalledWith('r3', 'approved'));
  });
});
