import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Settings from './Settings';
import { useAuthStore } from '../store/authStore';

vi.mock('../api/settings', () => ({
  getSettings: vi.fn(),
  updateSettings: vi.fn(),
  uploadCompanyLogo: vi.fn(),
}));

import { getSettings, updateSettings, uploadCompanyLogo } from '../api/settings';

const SAMPLE_SETTINGS = {
  company_name: 'Fuwa Co', address: 'Da Nang', timezone: 'Asia/Ho_Chi_Minh',
  gps_radius_meters: 100, default_start_time: '08:30', default_end_time: '17:30',
  default_tolerance_minutes: 10, default_work_days: [1, 2, 3, 4, 5], logo_url: null,
};

describe('Settings', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useAuthStore.setState({ user: { id: '1', full_name: 'Director A', role: 'DIRECTOR' }, accessToken: 'tok' });
    getSettings.mockResolvedValue(SAMPLE_SETTINGS);
  });

  it('loads and displays current settings', async () => {
    render(<Settings />);
    expect(await screen.findByDisplayValue('Fuwa Co')).toBeInTheDocument();
    expect(screen.getByDisplayValue('100')).toBeInTheDocument();
  });

  it('submits only the changed fields', async () => {
    updateSettings.mockResolvedValue({});
    render(<Settings />);
    await screen.findByDisplayValue('Fuwa Co');

    fireEvent.change(screen.getByLabelText('Bán kính GPS (m)'), { target: { value: '250' } });
    fireEvent.click(screen.getByRole('button', { name: 'Lưu thay đổi' }));

    await waitFor(() => {
      expect(updateSettings).toHaveBeenCalledWith({ gps_radius_meters: 250 });
    });
  });

  it('uploads a new logo', async () => {
    uploadCompanyLogo.mockResolvedValue({ logo_url: '/uploads/logo.png' });
    render(<Settings />);
    await screen.findByDisplayValue('Fuwa Co');

    const file = new File(['fake'], 'logo.png', { type: 'image/png' });
    const input = document.querySelector('input[type="file"]');
    fireEvent.change(input, { target: { files: [file] } });

    await waitFor(() => {
      expect(uploadCompanyLogo).toHaveBeenCalledWith(file);
    });
  });

  it('cache-busts the displayed logo src on re-upload and resets the file input', async () => {
    // The backend always returns the same literal URL ('/uploads/logo.png') for every
    // upload, before and after. Seed the initial logo with that same URL so this test
    // fails if the fix regresses to storing the raw API response verbatim.
    getSettings.mockResolvedValue({ ...SAMPLE_SETTINGS, logo_url: '/uploads/logo.png' });
    uploadCompanyLogo.mockResolvedValue({ logo_url: '/uploads/logo.png' });
    render(<Settings />);
    await screen.findByDisplayValue('Fuwa Co');

    const imgBefore = screen.getByAltText('Logo');
    const srcBefore = imgBefore.src;

    const file = new File(['fake'], 'logo.png', { type: 'image/png' });
    const input = document.querySelector('input[type="file"]');
    fireEvent.change(input, { target: { files: [file] } });

    await waitFor(() => {
      expect(uploadCompanyLogo).toHaveBeenCalledWith(file);
    });

    await waitFor(() => {
      const imgAfter = screen.getByAltText('Logo');
      expect(imgAfter.src).not.toBe(srcBefore);
    });
    expect(screen.getByAltText('Logo').src).toMatch(/\/uploads\/logo\.png\?t=\d+$/);

    // File input value must be cleared so re-selecting the identical file fires
    // another change event instead of silently doing nothing.
    expect(input.value).toBe('');
  });

  it('renders fields as disabled and hides save/upload controls for HR', async () => {
    useAuthStore.setState({ user: { id: '2', full_name: 'HR B', role: 'HR' }, accessToken: 'tok' });
    render(<Settings />);
    await screen.findByDisplayValue('Fuwa Co');

    expect(screen.getByLabelText('Tên công ty')).toBeDisabled();
    expect(screen.queryByRole('button', { name: 'Lưu thay đổi' })).not.toBeInTheDocument();
    expect(screen.queryByText('Đổi logo')).not.toBeInTheDocument();

    for (const dayLabel of ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN']) {
      expect(screen.getByRole('button', { name: dayLabel })).toBeDisabled();
    }
  });
});
