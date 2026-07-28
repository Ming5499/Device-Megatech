import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Employees from './Employees';
import { useAuthStore } from '../store/authStore';

vi.mock('../api/employees', () => ({
  getEmployees: vi.fn(),
  createEmployee: vi.fn(),
  updateEmployee: vi.fn(),
  deleteEmployee: vi.fn(),
  resetEmployeePassword: vi.fn(),
  uploadEmployeePhoto: vi.fn(),
  importEmployees: vi.fn(),
  enrollBiometric: vi.fn(),
  removeFromDevice: vi.fn(),
}));
vi.mock('../api/devices', () => ({ getDevices: vi.fn() }));
vi.mock('../api/departments', () => ({ getDepartments: vi.fn() }));
vi.mock('../api/shifts', () => ({ getShifts: vi.fn() }));
vi.mock('../api/offices', () => ({ getOffices: vi.fn() }));
vi.mock('../api/attendance', () => ({ getCalendar: vi.fn() }));
vi.mock('../api/reports', () => ({ getMonthlyReport: vi.fn() }));

import { getEmployees, createEmployee, updateEmployee, uploadEmployeePhoto, importEmployees, enrollBiometric, removeFromDevice } from '../api/employees';
import { getDevices } from '../api/devices';
import { getDepartments } from '../api/departments';
import { getShifts } from '../api/shifts';
import { getOffices } from '../api/offices';
import { getCalendar } from '../api/attendance';
import { getMonthlyReport } from '../api/reports';

describe('Employees', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useAuthStore.setState({ user: { id: '1', full_name: 'Director A', role: 'DIRECTOR' }, accessToken: 'tok' });
    getDepartments.mockResolvedValue([{ id: 'd1', name: 'IT', employee_count: 1, is_active: true }]);
    getShifts.mockResolvedValue([]);
    getOffices.mockResolvedValue([]);
    getDevices.mockResolvedValue([]);
    getEmployees.mockResolvedValue({
      employees: [
        {
          id: 'e1', full_name: 'Nguyen Van A', email: 'a@b.com', role: 'EMPLOYEE', job_title: 'Dev',
          department: { id: 'd1', name: 'IT' }, office: null, shift: { id: 's1', name: 'Ca sáng' },
          device_user_id: '007', allow_remote: false, is_active: true,
        },
      ],
      meta: { total: 1, page: 1, per_page: 50 },
    });
  });

  it('renders the employee list and opens the create modal', async () => {
    render(<Employees />);
    expect(await screen.findByText('Nguyen Van A')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '+ Thêm nhân viên' }));
    expect(screen.getByText('Thêm nhân viên')).toBeInTheDocument();
  });

  it('submits the create form', async () => {
    createEmployee.mockResolvedValue({ id: 'new' });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByRole('button', { name: '+ Thêm nhân viên' }));
    fireEvent.change(screen.getByLabelText('Họ tên'), { target: { value: 'Tran Thi B' } });
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'b@c.com' } });
    fireEvent.change(screen.getByLabelText('Mật khẩu'), { target: { value: 'secret123' } });
    fireEvent.click(screen.getByRole('button', { name: 'Lưu' }));

    await waitFor(() => {
      expect(createEmployee).toHaveBeenCalledWith(
        expect.objectContaining({ full_name: 'Tran Thi B', email: 'b@c.com', password: 'secret123', role: 'EMPLOYEE' })
      );
    });
  });

  it('uploads a photo for an existing employee from the edit modal', async () => {
    uploadEmployeePhoto.mockResolvedValue({ photo_url: '/uploads/photos/abc.jpg' });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByText('Sửa'));
    const file = new File(['fake'], 'photo.jpg', { type: 'image/jpeg' });
    const input = screen.getByLabelText('Đổi ảnh đại diện');
    fireEvent.change(input, { target: { files: [file] } });

    await waitFor(() => {
      expect(uploadEmployeePhoto).toHaveBeenCalledWith('e1', file);
    });
  });

  it('submits an updated attention_note from the edit modal', async () => {
    render(<Employees />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByText('Sửa'));
    fireEvent.change(screen.getByLabelText('Ghi chú cần chú ý'), { target: { value: 'Nhắc gặp HR gấp' } });
    fireEvent.click(screen.getByRole('button', { name: 'Lưu' }));

    await waitFor(() => {
      expect(updateEmployee).toHaveBeenCalledWith('e1', expect.objectContaining({ attention_note: 'Nhắc gặp HR gấp' }));
    });
  });

  it('shows a pending badge next to an employee with an unacknowledged attention_note', async () => {
    getEmployees.mockResolvedValue({
      employees: [
        {
          id: 'e1', full_name: 'Nguyen Van A', email: 'a@b.com', role: 'EMPLOYEE', job_title: 'Dev',
          department: { id: 'd1', name: 'IT' }, office: null, shift: { id: 's1', name: 'Ca sáng' },
          device_user_id: '007', allow_remote: false, is_active: true,
          attention_note: 'Nhắc gặp HR gấp', attention_note_acknowledged_at: null,
        },
      ],
      meta: { total: 1, page: 1, per_page: 50 },
    });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');
    expect(screen.getByText('Chờ thông báo')).toBeInTheDocument();
  });

  it('does not show a pending badge once the attention_note has been acknowledged', async () => {
    getEmployees.mockResolvedValue({
      employees: [
        {
          id: 'e1', full_name: 'Nguyen Van A', email: 'a@b.com', role: 'EMPLOYEE', job_title: 'Dev',
          department: { id: 'd1', name: 'IT' }, office: null, shift: { id: 's1', name: 'Ca sáng' },
          device_user_id: '007', allow_remote: false, is_active: true,
          attention_note: 'Nhắc gặp HR gấp', attention_note_acknowledged_at: '2026-07-25T02:00:00+00:00',
        },
      ],
      meta: { total: 1, page: 1, per_page: 50 },
    });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');
    expect(screen.queryByText('Chờ thông báo')).not.toBeInTheDocument();
  });

  it('opens the enrollment modal, submits, and shows the confirmation message', async () => {
    getDevices.mockResolvedValue([{ id: 'dev1', name: 'May Cong Chinh', office: null }]);
    enrollBiometric.mockResolvedValue({ message: 'Đã gửi lệnh — yêu cầu nhân viên tới thiết bị để hoàn tất đăng ký' });
    getEmployees.mockResolvedValue({
      employees: [
        {
          id: 'e1', full_name: 'Nguyen Van A', email: 'a@b.com', role: 'EMPLOYEE', job_title: 'Dev',
          department: { id: 'd1', name: 'IT' }, office: null, shift: { id: 's1', name: 'Ca sáng' },
          device_user_id: '1001', allow_remote: false, is_active: true,
          fingerprint_enrolled_at: null, face_enrolled_at: null,
        },
      ],
      meta: { total: 1, page: 1, per_page: 50 },
    });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByRole('button', { name: 'Đăng ký sinh trắc học' }));
    fireEvent.change(screen.getByLabelText('Thiết bị'), { target: { value: 'dev1' } });
    fireEvent.click(screen.getByRole('button', { name: 'Gửi lệnh' }));

    await waitFor(() => {
      expect(enrollBiometric).toHaveBeenCalledWith('e1', { device_id: 'dev1', biometric_type: 'fingerprint' });
    });
    expect(await screen.findByText('Đã gửi lệnh — yêu cầu nhân viên tới thiết bị để hoàn tất đăng ký')).toBeInTheDocument();
  });

  it('removes an employee from a selected device and shows the confirmation message', async () => {
    getDevices.mockResolvedValue([{ id: 'dev1', name: 'May Cong Chinh', office: null }]);
    removeFromDevice.mockResolvedValue({ message: 'Đã xoá nhân viên khỏi thiết bị' });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByRole('button', { name: 'Xoá khỏi thiết bị' }));
    fireEvent.change(screen.getByLabelText('Thiết bị'), { target: { value: 'dev1' } });
    fireEvent.click(screen.getByRole('button', { name: 'Xác nhận xoá' }));

    await waitFor(() => {
      expect(removeFromDevice).toHaveBeenCalledWith('e1', { device_id: 'dev1' });
    });
    expect(await screen.findByText('Đã xoá nhân viên khỏi thiết bị')).toBeInTheDocument();
  });

  it('does not show the enroll button for an employee with no device_user_id', async () => {
    getDevices.mockResolvedValue([]);
    getEmployees.mockResolvedValue({
      employees: [
        {
          id: 'e2', full_name: 'Tran Thi C', email: 'c@b.com', role: 'EMPLOYEE', job_title: 'Dev',
          department: null, office: null, shift: null,
          device_user_id: null, allow_remote: false, is_active: true,
          fingerprint_enrolled_at: null, face_enrolled_at: null,
        },
      ],
      meta: { total: 1, page: 1, per_page: 50 },
    });
    render(<Employees />);
    await screen.findByText('Tran Thi C');
    expect(screen.queryByRole('button', { name: 'Đăng ký sinh trắc học' })).not.toBeInTheDocument();
  });

  it('shows enrolled badges only for biometric types the employee has completed', async () => {
    getDevices.mockResolvedValue([]);
    getEmployees.mockResolvedValue({
      employees: [
        {
          id: 'e3', full_name: 'Le Van D', email: 'd@b.com', role: 'EMPLOYEE', job_title: 'Dev',
          department: null, office: null, shift: null,
          device_user_id: '1003', allow_remote: false, is_active: true,
          fingerprint_enrolled_at: '2026-07-25T02:00:00+00:00', face_enrolled_at: null,
        },
      ],
      meta: { total: 1, page: 1, per_page: 50 },
    });
    render(<Employees />);
    await screen.findByText('Le Van D');
    expect(screen.getByText('Vân tay ✓')).toBeInTheDocument();
    expect(screen.queryByText('Khuôn mặt ✓')).not.toBeInTheDocument();
  });

  it('opens the profile modal and loads calendar + monthly stats when clicking an employee name', async () => {
    getCalendar.mockResolvedValue({
      month: 7,
      year: 2026,
      working_days: [1, 2, 3, 4, 5],
      employees: [
        {
          id: 'e1', full_name: 'Nguyen Van A', department: 'IT', shift: 'Ca sáng',
          calendar: { '2026-07-01': { id: 'r1', status: 'on_time' } },
        },
      ],
    });
    getMonthlyReport.mockResolvedValue({
      period: '01/07/2026 - 31/07/2026',
      records: [
        {
          employee: { id: 'e1', full_name: 'Nguyen Van A' }, department: 'IT', shift: 'Ca sáng',
          on_time: 19, late: 2, absent: 1, incomplete: 0, total_working_days: 23,
        },
      ],
    });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByText('Nguyen Van A'));

    await waitFor(() => {
      expect(getCalendar).toHaveBeenCalledWith(expect.any(Number), expect.any(Number), { emp_id: 'e1' });
      expect(getMonthlyReport).toHaveBeenCalledWith(expect.objectContaining({ emp_id: 'e1' }));
    });
    await screen.findByText('Đúng giờ');
    // Scoped to the stat's own container: a bare findByText('19') would be ambiguous
    // since the mini calendar also renders a plain "19" day-of-month span.
    expect(screen.getByText('Đúng giờ').parentElement).toHaveTextContent('19');
  });

  it('shows a fallback message when the employee has no attendance data this month', async () => {
    getCalendar.mockResolvedValue({ month: 7, year: 2026, working_days: [], employees: [] });
    getMonthlyReport.mockResolvedValue({ period: '01/07/2026 - 31/07/2026', records: [] });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByText('Nguyen Van A'));

    expect(await screen.findByText('Chưa có dữ liệu chấm công tháng này')).toBeInTheDocument();
    expect(await screen.findByText('Chưa có thống kê (nhân viên chưa được gán ca)')).toBeInTheDocument();
  });

  it('refetches calendar and report data when navigating to a different month', async () => {
    getCalendar.mockResolvedValue({ month: 7, year: 2026, working_days: [], employees: [] });
    getMonthlyReport.mockResolvedValue({ period: '01/07/2026 - 31/07/2026', records: [] });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByText('Nguyen Van A'));
    await waitFor(() => expect(getCalendar).toHaveBeenCalledTimes(1));

    fireEvent.click(screen.getByRole('button', { name: '‹' }));

    await waitFor(() => expect(getCalendar).toHaveBeenCalledTimes(2));
    expect(getMonthlyReport).toHaveBeenCalledTimes(2);
  });

  it('imports employees from an Excel file and shows the result summary', async () => {
    importEmployees.mockResolvedValue({
      created: [{ row: 2, employee_id: 'new1', email: 'new1@company.com', temp_password: 'Xk9#mQ2p1234' }],
      errors: [{ row: 3, message: "Phòng ban 'Sales' không tồn tại" }],
    });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');

    const file = new File(['fake xlsx content'], 'employees.xlsx', {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    });
    const input = screen.getByLabelText('Import Excel');
    fireEvent.change(input, { target: { files: [file] } });

    await waitFor(() => {
      expect(importEmployees).toHaveBeenCalledWith(file);
    });
    expect(await screen.findByText(/Đã tạo thành công/)).toBeInTheDocument();
    expect(screen.getByText(/Phòng ban 'Sales' không tồn tại/)).toBeInTheDocument();
  });

  it('shows an error message when the import request fails', async () => {
    importEmployees.mockRejectedValue({ response: { data: { error: { message: 'File không hợp lệ' } } } });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');

    const file = new File(['not excel'], 'notes.txt', { type: 'text/plain' });
    const input = screen.getByLabelText('Import Excel');
    fireEvent.change(input, { target: { files: [file] } });

    expect(await screen.findByText('File không hợp lệ')).toBeInTheDocument();
  });
});
