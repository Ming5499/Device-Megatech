import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import CheckinLocationsPanel from './CheckinLocationsPanel';

vi.mock('../../api/checkinLocations', () => ({
  getCheckinLocations: vi.fn(),
  createCheckinLocation: vi.fn(),
  reviewCheckinLocation: vi.fn(),
}));

import { getCheckinLocations, createCheckinLocation, reviewCheckinLocation } from '../../api/checkinLocations';

describe('CheckinLocationsPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    getCheckinLocations.mockResolvedValue([
      { id: 'l1', name: 'Khách hàng ABC', address: '', latitude: 16.0, longitude: 108.0, approval_status: 'pending', created_by: 'e1' },
      { id: 'l2', name: 'Chi nhánh HN', address: '', latitude: 21.0, longitude: 105.0, approval_status: 'approved', created_by: null },
    ]);
  });

  it('renders locations with approval status badges', async () => {
    render(<CheckinLocationsPanel />);
    expect(await screen.findByText('Khách hàng ABC')).toBeInTheDocument();
    expect(screen.getByText('Chờ duyệt')).toBeInTheDocument();
    expect(screen.getByText('Đã duyệt')).toBeInTheDocument();
  });

  it('approves a pending location', async () => {
    reviewCheckinLocation.mockResolvedValue({});
    render(<CheckinLocationsPanel />);
    await screen.findByText('Khách hàng ABC');

    fireEvent.click(screen.getByRole('button', { name: 'Duyệt' }));

    await waitFor(() => expect(reviewCheckinLocation).toHaveBeenCalledWith('l1', 'approved'));
  });

  it('creates a new location via the form', async () => {
    createCheckinLocation.mockResolvedValue({});
    render(<CheckinLocationsPanel />);
    await screen.findByText('Khách hàng ABC');

    fireEvent.change(screen.getByLabelText('Tên địa điểm'), { target: { value: 'Kho HCM' } });
    fireEvent.change(screen.getByLabelText('Vĩ độ (lat)'), { target: { value: '10.5' } });
    fireEvent.change(screen.getByLabelText('Kinh độ (lng)'), { target: { value: '106.5' } });
    fireEvent.click(screen.getByRole('button', { name: 'Thêm địa điểm' }));

    await waitFor(() =>
      expect(createCheckinLocation).toHaveBeenCalledWith(
        expect.objectContaining({ name: 'Kho HCM', latitude: 10.5, longitude: 106.5 })
      )
    );
  });

  it('disables submit and does not create a (0,0) location when latitude/longitude are left blank', async () => {
    // Regression: Number('') === 0 used to silently create an approved location at (0°, 0°).
    render(<CheckinLocationsPanel />);
    await screen.findByText('Khách hàng ABC');

    fireEvent.change(screen.getByLabelText('Tên địa điểm'), { target: { value: 'Kho Thiếu Toạ Độ' } });
    expect(screen.getByRole('button', { name: 'Thêm địa điểm' })).toBeDisabled();

    fireEvent.click(screen.getByRole('button', { name: 'Thêm địa điểm' }));
    expect(createCheckinLocation).not.toHaveBeenCalled();
  });
});
