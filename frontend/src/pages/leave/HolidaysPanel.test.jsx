import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import HolidaysPanel from './HolidaysPanel';

vi.mock('../../api/holidays', () => ({
  getHolidays: vi.fn(),
  createHoliday: vi.fn(),
  updateHoliday: vi.fn(),
}));

import { getHolidays, createHoliday, updateHoliday } from '../../api/holidays';

describe('HolidaysPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    getHolidays.mockResolvedValue([{ id: 'h1', name: 'Tết Dương lịch', date_from: '2026-01-01', date_to: '2026-01-01', is_active: true }]);
  });

  it('renders existing holidays', async () => {
    render(<HolidaysPanel />);
    expect(await screen.findByText('Tết Dương lịch')).toBeInTheDocument();
  });

  it('creates a multi-day holiday', async () => {
    createHoliday.mockResolvedValue({ id: 'h2' });
    render(<HolidaysPanel />);
    await screen.findByText('Tết Dương lịch');

    fireEvent.change(screen.getByLabelText('Tên ngày lễ'), { target: { value: 'Tết Nguyên Đán' } });
    fireEvent.change(screen.getByLabelText('Ngày bắt đầu'), { target: { value: '2026-02-16' } });
    fireEvent.change(screen.getByLabelText('Ngày kết thúc'), { target: { value: '2026-02-20' } });
    fireEvent.click(screen.getByRole('button', { name: 'Thêm' }));

    await waitFor(() =>
      expect(createHoliday).toHaveBeenCalledWith({ name: 'Tết Nguyên Đán', date_from: '2026-02-16', date_to: '2026-02-20' })
    );
  });

  it('soft-deletes via Xoá', async () => {
    updateHoliday.mockResolvedValue({ id: 'h1', is_active: false });
    render(<HolidaysPanel />);
    await screen.findByText('Tết Dương lịch');

    fireEvent.click(screen.getByRole('button', { name: 'Xoá' }));

    await waitFor(() => expect(updateHoliday).toHaveBeenCalledWith('h1', { is_active: false }));
  });

  it('edits an existing holiday inline via Sửa/Lưu', async () => {
    updateHoliday.mockResolvedValue({ id: 'h1', name: 'Tết Dương lịch (sửa)', date_from: '2026-01-01', date_to: '2026-01-01', is_active: true });
    render(<HolidaysPanel />);
    await screen.findByText('Tết Dương lịch');

    fireEvent.click(screen.getByRole('button', { name: 'Sửa' }));
    fireEvent.change(screen.getByDisplayValue('Tết Dương lịch'), { target: { value: 'Tết Dương lịch (sửa)' } });
    fireEvent.click(screen.getByRole('button', { name: 'Lưu' }));

    await waitFor(() =>
      expect(updateHoliday).toHaveBeenCalledWith(
        'h1',
        expect.objectContaining({ name: 'Tết Dương lịch (sửa)', date_from: '2026-01-01', date_to: '2026-01-01' })
      )
    );
  });
});
