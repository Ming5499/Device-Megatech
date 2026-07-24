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
}));
vi.mock('../api/departments', () => ({ getDepartments: vi.fn() }));
vi.mock('../api/shifts', () => ({ getShifts: vi.fn() }));
vi.mock('../api/offices', () => ({ getOffices: vi.fn() }));

import { getEmployees, createEmployee, uploadEmployeePhoto } from '../api/employees';
import { getDepartments } from '../api/departments';
import { getShifts } from '../api/shifts';
import { getOffices } from '../api/offices';

describe('Employees', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useAuthStore.setState({ user: { id: '1', full_name: 'Director A', role: 'DIRECTOR' }, accessToken: 'tok' });
    getDepartments.mockResolvedValue([{ id: 'd1', name: 'IT', employee_count: 1, is_active: true }]);
    getShifts.mockResolvedValue([]);
    getOffices.mockResolvedValue([]);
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
    const input = document.querySelector('input[type="file"]');
    fireEvent.change(input, { target: { files: [file] } });

    await waitFor(() => {
      expect(uploadEmployeePhoto).toHaveBeenCalledWith('e1', file);
    });
  });
});
