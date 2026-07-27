import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import RemoteCheckin from './RemoteCheckin';

vi.mock('../api/attendance', () => ({
  postRemoteCheckin: vi.fn(),
  postRegisterLocation: vi.fn(),
}));

import { postRemoteCheckin, postRegisterLocation } from '../api/attendance';

function mockCamera() {
  const track = { stop: vi.fn() };
  global.navigator.mediaDevices = {
    getUserMedia: vi.fn().mockResolvedValue({ getTracks: () => [track] }),
  };
  return track;
}

describe('RemoteCheckin', () => {
  let cameraTrack;

  beforeEach(() => {
    vi.clearAllMocks();
    global.navigator.geolocation = { getCurrentPosition: vi.fn() };
    cameraTrack = mockCamera();
    // jsdom has no real <video>/<canvas> pixel pipeline -- stub the capture output.
    HTMLCanvasElement.prototype.getContext = vi.fn(() => ({ drawImage: vi.fn() }));
    HTMLCanvasElement.prototype.toBlob = vi.fn((cb) => cb(new Blob(['fake'], { type: 'image/jpeg' })));
  });

  function checkinAndOpenCamera() {
    global.navigator.geolocation.getCurrentPosition.mockImplementation((success) => {
      success({ coords: { latitude: 16.0678, longitude: 108.2208, accuracy: 10 } });
    });
    fireEvent.click(screen.getByRole('button', { name: 'Chấm công' }));
  }

  it('captures a photo then submits with the position and photo', async () => {
    postRemoteCheckin.mockResolvedValue({
      id: 'r1', action: 'check_in', check_in_time: '2026-07-27T01:20:00+00:00', check_out_time: null,
      distance_meters: 12, matched_location: { name: 'Trụ sở chính', type: 'office' }, review_status: 'approved',
    });

    render(<RemoteCheckin />);
    checkinAndOpenCamera();

    await screen.findByRole('button', { name: 'Chụp ảnh' });
    fireEvent.click(screen.getByRole('button', { name: 'Chụp ảnh' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Gửi' }));

    expect(await screen.findByText(/Đã check-in/)).toBeInTheDocument();
    expect(postRemoteCheckin).toHaveBeenCalledWith(
      expect.objectContaining({ latitude: 16.0678, longitude: 108.2208, accuracy: 10, photo: expect.any(Blob) })
    );
  });

  it('shows a pending-review banner with a register-location button when out of range', async () => {
    postRemoteCheckin.mockResolvedValue({
      id: 'r1', action: 'check_in', check_in_time: '2026-07-27T01:20:00+00:00', check_out_time: null,
      distance_meters: 2395, matched_location: null, review_status: 'pending',
    });

    render(<RemoteCheckin />);
    checkinAndOpenCamera();
    await screen.findByRole('button', { name: 'Chụp ảnh' });
    fireEvent.click(screen.getByRole('button', { name: 'Chụp ảnh' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Gửi' }));

    expect(await screen.findByText(/HR sẽ xem xét/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Đăng ký địa điểm này' })).toBeInTheDocument();
  });

  it('registers a new location from the pending-review screen', async () => {
    postRemoteCheckin.mockResolvedValue({
      id: 'r1', action: 'check_in', check_in_time: '2026-07-27T01:20:00+00:00', check_out_time: null,
      distance_meters: 2395, matched_location: null, review_status: 'pending',
    });
    postRegisterLocation.mockResolvedValue({ id: 'l1', approval_status: 'pending' });

    render(<RemoteCheckin />);
    checkinAndOpenCamera();
    await screen.findByRole('button', { name: 'Chụp ảnh' });
    fireEvent.click(screen.getByRole('button', { name: 'Chụp ảnh' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Gửi' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Đăng ký địa điểm này' }));

    fireEvent.change(screen.getByLabelText('Tên địa điểm'), { target: { value: 'Khách hàng XYZ' } });
    fireEvent.click(screen.getByRole('button', { name: 'Gửi đăng ký' }));

    await waitFor(() =>
      expect(postRegisterLocation).toHaveBeenCalledWith(
        expect.objectContaining({ name: 'Khách hàng XYZ', latitude: 16.0678, longitude: 108.2208 })
      )
    );
    expect(await screen.findByText(/Đã gửi, chờ HR duyệt/)).toBeInTheDocument();
  });

  it('shows the backend error message when the API call fails, allows retry, and stops the camera', async () => {
    postRemoteCheckin.mockRejectedValue({
      response: { data: { error: { code: 'LOCATION_TOO_FAR', message: 'Vị trí cách cơ sở 523m, giới hạn 100m' } } },
    });

    render(<RemoteCheckin />);
    checkinAndOpenCamera();
    await screen.findByRole('button', { name: 'Chụp ảnh' });
    fireEvent.click(screen.getByRole('button', { name: 'Chụp ảnh' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Gửi' }));

    expect(await screen.findByText('Vị trí cách cơ sở 523m, giới hạn 100m')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Chấm công' })).toBeInTheDocument();
    expect(cameraTrack.stop).toHaveBeenCalled();
  });

  it('shows an error message when geolocation permission is denied', async () => {
    global.navigator.geolocation.getCurrentPosition.mockImplementation((_success, error) => {
      error({ code: 1, message: 'User denied Geolocation' });
    });

    render(<RemoteCheckin />);
    fireEvent.click(screen.getByRole('button', { name: 'Chấm công' }));

    expect(await screen.findByText(/Không lấy được vị trí/)).toBeInTheDocument();
  });

  it('shows an error message when camera permission is denied', async () => {
    global.navigator.geolocation.getCurrentPosition.mockImplementation((success) => {
      success({ coords: { latitude: 16.0678, longitude: 108.2208, accuracy: 10 } });
    });
    global.navigator.mediaDevices.getUserMedia = vi.fn().mockRejectedValue(new Error('denied'));

    render(<RemoteCheckin />);
    fireEvent.click(screen.getByRole('button', { name: 'Chấm công' }));

    expect(await screen.findByText(/Không truy cập được camera/)).toBeInTheDocument();
  });
});
