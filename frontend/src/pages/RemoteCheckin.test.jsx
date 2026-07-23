import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import RemoteCheckin from './RemoteCheckin';

vi.mock('../api/attendance', () => ({
  postRemoteCheckin: vi.fn(),
}));

import { postRemoteCheckin } from '../api/attendance';

describe('RemoteCheckin', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    global.navigator.geolocation = { getCurrentPosition: vi.fn() };
  });

  it('checks in and shows the result on success', async () => {
    global.navigator.geolocation.getCurrentPosition.mockImplementation((success) => {
      success({ coords: { latitude: 16.0678, longitude: 108.2208, accuracy: 10 } });
    });
    postRemoteCheckin.mockResolvedValue({
      id: 'r1', status: 'on_time', action: 'check_in',
      check_in_time: '2026-07-23T01:20:00+00:00', check_out_time: null,
      distance_meters: 12, office: 'Trụ sở chính',
    });

    render(<RemoteCheckin />);
    fireEvent.click(screen.getByRole('button', { name: 'Chấm công' }));

    expect(await screen.findByText(/Đã check-in/)).toBeInTheDocument();
    expect(postRemoteCheckin).toHaveBeenCalledWith({ latitude: 16.0678, longitude: 108.2208, accuracy: 10 });
  });

  it('shows an error message when geolocation permission is denied', async () => {
    global.navigator.geolocation.getCurrentPosition.mockImplementation((_success, error) => {
      error({ code: 1, message: 'User denied Geolocation' });
    });

    render(<RemoteCheckin />);
    fireEvent.click(screen.getByRole('button', { name: 'Chấm công' }));

    expect(await screen.findByText(/Không lấy được vị trí/)).toBeInTheDocument();
  });

  it('shows the backend error message when the API call fails', async () => {
    global.navigator.geolocation.getCurrentPosition.mockImplementation((success) => {
      success({ coords: { latitude: 16.0678, longitude: 108.2208, accuracy: 10 } });
    });
    postRemoteCheckin.mockRejectedValue({
      response: { data: { error: { code: 'LOCATION_TOO_FAR', message: 'Vị trí cách cơ sở 523m, giới hạn 100m' } } },
    });

    render(<RemoteCheckin />);
    fireEvent.click(screen.getByRole('button', { name: 'Chấm công' }));

    expect(await screen.findByText('Vị trí cách cơ sở 523m, giới hạn 100m')).toBeInTheDocument();
  });
});
