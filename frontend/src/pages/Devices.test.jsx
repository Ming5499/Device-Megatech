import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Devices from './Devices';
import { useAuthStore } from '../store/authStore';

vi.mock('../api/devices', () => ({
  getDevices: vi.fn(),
  createDevice: vi.fn(),
  updateDevice: vi.fn(),
  pingDevice: vi.fn(),
  syncDeviceTime: vi.fn(),
  syncDeviceUsers: vi.fn(),
  getDeviceEvents: vi.fn(),
  createKioskToken: vi.fn(),
}));
vi.mock('../api/offices', () => ({ getOffices: vi.fn() }));

import { getDevices, updateDevice, pingDevice, getDeviceEvents, createKioskToken } from '../api/devices';
import { getOffices } from '../api/offices';

describe('Devices', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useAuthStore.setState({ user: { id: '1', full_name: 'Director A', role: 'DIRECTOR' }, accessToken: 'tok' });
    getOffices.mockResolvedValue([]);
    getDevices.mockResolvedValue([
      { id: 'dev1', name: 'May cong 1', serial_number: 'SN001', ip_address: '192.168.1.10', port: 4370, office: null, last_online_at: null, status: 'online', firmware_version: '1.0' },
    ]);
  });

  it('renders the device list and pings a device', async () => {
    pingDevice.mockResolvedValue({ reachable: true, latency_ms: 12 });
    render(<Devices />);
    expect(await screen.findByText('May cong 1')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Ping' }));
    expect(await screen.findByText('Phản hồi sau 12ms')).toBeInTheDocument();
  });

  it('shows device logs after selecting a device on the Logs tab', async () => {
    getDeviceEvents.mockResolvedValue([
      { id: 'ev1', device_user_id: '007', employee_name: 'Nguyen Van A', event_type: 'checkin', event_time: '2026-07-22T01:10:00+00:00', verify_mode: 'face', processed: true },
    ]);
    render(<Devices />);
    await screen.findByText('May cong 1');

    fireEvent.click(screen.getByText('Device Logs'));
    fireEvent.change(screen.getByLabelText('Chọn thiết bị'), { target: { value: 'dev1' } });

    expect(await screen.findByText('Nguyen Van A')).toBeInTheDocument();
  });

  it('creates a kiosk token and shows the setup URL', async () => {
    createKioskToken.mockResolvedValue({ kiosk_token: 'abc123', setup_url: 'https://domain/kiosk?t=abc123' });
    render(<Devices />);
    await screen.findByText('May cong 1');

    fireEvent.click(screen.getByRole('button', { name: 'Tạo Kiosk Token' }));

    await waitFor(() => {
      expect(createKioskToken).toHaveBeenCalledWith('dev1');
    });
    expect(await screen.findByText('https://domain/kiosk?t=abc123')).toBeInTheDocument();
  });

  it('edits a device with no office/IP and normalizes empty fields to null', async () => {
    getDevices.mockResolvedValue([
      { id: 'dev1', name: 'May cong 1', serial_number: 'SN001', ip_address: null, port: 4370, office: null, last_online_at: null, status: 'offline', firmware_version: '1.0', comm_key: 0 },
    ]);
    updateDevice.mockResolvedValue({});
    render(<Devices />);
    await screen.findByText('May cong 1');

    fireEvent.click(screen.getByRole('button', { name: 'Sửa' }));
    fireEvent.change(screen.getByLabelText('Mã số kết nối'), { target: { value: '123456' } });
    fireEvent.click(screen.getByRole('button', { name: 'Lưu' }));

    await waitFor(() => {
      expect(updateDevice).toHaveBeenCalledWith(
        'dev1',
        expect.objectContaining({ office_id: null, ip_address: null })
      );
    });
  });
});
