import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ShiftsPanel from './ShiftsPanel';

vi.mock('../../api/shifts', () => ({
  getShifts: vi.fn(),
  createShift: vi.fn(),
  updateShift: vi.fn(),
}));

import { getShifts, createShift } from '../../api/shifts';

describe('ShiftsPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    getShifts.mockResolvedValue([]);
  });

  it('submits the create form with the entered fields', async () => {
    createShift.mockResolvedValue({ id: 'new' });
    render(<ShiftsPanel />);
    await waitFor(() => expect(getShifts).toHaveBeenCalled());

    fireEvent.change(screen.getByLabelText('Tên ca'), { target: { value: 'Ca sáng' } });
    fireEvent.change(screen.getByLabelText('Giờ vào (HH:MM)'), { target: { value: '08:00' } });
    fireEvent.change(screen.getByLabelText('Giờ ra (HH:MM)'), { target: { value: '16:00' } });
    fireEvent.click(screen.getByRole('button', { name: 'Thêm ca làm' }));

    await waitFor(() => {
      expect(createShift).toHaveBeenCalledWith(
        expect.objectContaining({ name: 'Ca sáng', start_time: '08:00', end_time: '16:00', working_days: [1, 2, 3, 4, 5] })
      );
    });
  });
});
