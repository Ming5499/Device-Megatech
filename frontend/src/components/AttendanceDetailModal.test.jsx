import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import AttendanceDetailModal from './AttendanceDetailModal';

vi.mock('./AttendanceLocationMap', () => ({
  default: ({ location }) => <div data-testid="location-map" data-lat={location.check_in_lat} />,
}));

const BASE_DETAIL = {
  id: 'r1',
  employee: { id: 'e1', full_name: 'Nguyen Van A' },
  shift: { name: 'Ca sáng', start_time: '08:00', end_time: '17:00' },
  date: '2026-07-01',
  check_in_time: '2026-07-01T01:10:00+00:00',
  check_out_time: null,
  status: 'on_time',
  type: 'onsite',
  device: null,
  note: '',
  location: null,
};

describe('AttendanceDetailModal', () => {
  it('renders employee/shift info and does not render the map when location is null', () => {
    render(<AttendanceDetailModal open detail={BASE_DETAIL} onClose={() => {}} onSave={() => {}} saveError="" />);
    expect(screen.getByText('Nguyen Van A')).toBeInTheDocument();
    expect(screen.queryByTestId('location-map')).not.toBeInTheDocument();
  });

  it('renders the map when location is present', () => {
    const detail = { ...BASE_DETAIL, type: 'remote', location: { check_in_lat: 16.05, check_in_lng: 108.2, office: null } };
    render(<AttendanceDetailModal open detail={detail} onClose={() => {}} onSave={() => {}} saveError="" />);
    expect(screen.getByTestId('location-map')).toHaveAttribute('data-lat', '16.05');
  });

  it('calls onSave with the edited note and unchanged times on save', async () => {
    const onSave = vi.fn();
    render(<AttendanceDetailModal open detail={BASE_DETAIL} onClose={() => {}} onSave={onSave} saveError="" />);
    fireEvent.change(screen.getByLabelText('Ghi chú'), { target: { value: 'Đi công tác' } });
    fireEvent.click(screen.getByRole('button', { name: 'Lưu' }));
    await waitFor(() => {
      expect(onSave).toHaveBeenCalledWith(expect.objectContaining({ note: 'Đi công tác' }));
    });
  });

  it('does not corrupt check_in_time on a no-op time save (VN-timezone round-trip regression)', async () => {
    const originalCheckIn = '2026-07-22T01:10:00+00:00';
    const detail = { ...BASE_DETAIL, check_in_time: originalCheckIn };
    const onSave = vi.fn();
    render(<AttendanceDetailModal open detail={detail} onClose={() => {}} onSave={onSave} saveError="" />);
    fireEvent.change(screen.getByLabelText('Ghi chú'), { target: { value: 'Sửa lỗi chính tả' } });
    fireEvent.click(screen.getByRole('button', { name: 'Lưu' }));
    await waitFor(() => {
      expect(onSave).toHaveBeenCalledWith(expect.objectContaining({
        check_in_time: new Date(originalCheckIn).toISOString(),
      }));
    });
  });

  it('shows selfie photos and review actions when review_status is pending', async () => {
    const onReview = vi.fn();
    render(
      <AttendanceDetailModal
        open
        detail={{
          id: 'r1',
          employee: { full_name: 'A' },
          shift: { name: 'Ca 1' },
          check_in_time: '2026-07-27T01:00:00+00:00',
          check_out_time: null,
          note: '',
          location: null,
          type: 'remote',
          review_status: 'pending',
          check_in_photo_url: '/uploads/attendance-selfies/a.jpg',
          check_out_photo_url: null,
        }}
        onClose={() => {}}
        onSave={() => {}}
        onReview={onReview}
        saveError=""
      />
    );

    expect(screen.getByAltText('Selfie check-in')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Duyệt' }));
    expect(onReview).toHaveBeenCalledWith('r1', 'approved');
  });
});
