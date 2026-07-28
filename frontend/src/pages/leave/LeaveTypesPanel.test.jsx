import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LeaveTypesPanel from './LeaveTypesPanel';

vi.mock('../../api/leaveTypes', () => ({
  getLeaveTypes: vi.fn(),
  createLeaveType: vi.fn(),
  updateLeaveType: vi.fn(),
}));

import { getLeaveTypes, createLeaveType, updateLeaveType } from '../../api/leaveTypes';

describe('LeaveTypesPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    getLeaveTypes.mockResolvedValue([
      { id: 't1', name: 'Nghỉ phép năm', color: '#2E6FF2', requires_allocation: true, is_active: true },
    ]);
  });

  it('renders existing leave types', async () => {
    render(<LeaveTypesPanel />);
    expect(await screen.findByText('Nghỉ phép năm')).toBeInTheDocument();
    expect(screen.getByText('Có')).toBeInTheDocument();
  });

  it('creates a new leave type', async () => {
    createLeaveType.mockResolvedValue({ id: 't2' });
    render(<LeaveTypesPanel />);
    await screen.findByText('Nghỉ phép năm');

    fireEvent.change(screen.getByLabelText('Tên loại ngày nghỉ'), { target: { value: 'Nghỉ không lương' } });
    fireEvent.click(screen.getByLabelText('Yêu cầu phân bổ trước'));
    fireEvent.click(screen.getByRole('button', { name: 'Tạo mới' }));

    await waitFor(() =>
      expect(createLeaveType).toHaveBeenCalledWith(
        expect.objectContaining({ name: 'Nghỉ không lương', requires_allocation: false })
      )
    );
  });

  it('soft-deletes via Xoá', async () => {
    updateLeaveType.mockResolvedValue({ id: 't1', is_active: false });
    render(<LeaveTypesPanel />);
    await screen.findByText('Nghỉ phép năm');

    fireEvent.click(screen.getByRole('button', { name: 'Xoá' }));

    await waitFor(() => expect(updateLeaveType).toHaveBeenCalledWith('t1', { is_active: false }));
  });

  it('edits an existing leave type inline via Sửa/Lưu', async () => {
    updateLeaveType.mockResolvedValue({ id: 't1', name: 'Nghỉ phép năm (sửa)', color: '#2E6FF2', requires_allocation: true, is_active: true });
    render(<LeaveTypesPanel />);
    await screen.findByText('Nghỉ phép năm');

    fireEvent.click(screen.getByRole('button', { name: 'Sửa' }));
    fireEvent.change(screen.getByDisplayValue('Nghỉ phép năm'), { target: { value: 'Nghỉ phép năm (sửa)' } });
    fireEvent.click(screen.getByRole('button', { name: 'Lưu' }));

    await waitFor(() =>
      expect(updateLeaveType).toHaveBeenCalledWith(
        't1',
        expect.objectContaining({ name: 'Nghỉ phép năm (sửa)', color: '#2E6FF2', requires_allocation: true })
      )
    );
  });
});
