import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import Kiosk from './Kiosk';

vi.mock('../api/kiosk', () => ({
  bootstrapKioskSession: vi.fn(),
  getRecentEvents: vi.fn(),
  searchKioskEmployees: vi.fn(),
  postVisitorLog: vi.fn(),
  postKioskManualAttendance: vi.fn(),
  getCompanyInfo: vi.fn(),
}));

import {
  bootstrapKioskSession, getRecentEvents, searchKioskEmployees, postVisitorLog, postKioskManualAttendance, getCompanyInfo,
} from '../api/kiosk';

describe('Kiosk', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.useFakeTimers();
    getRecentEvents.mockResolvedValue([
      { employee_name: 'Nguyen Van A', photo_url: null, department: 'IT', check_in_time: '2026-07-23T01:00:00+00:00', status: 'on_time', status_label: 'Đúng giờ', verify_mode: 'face' },
    ]);
    getCompanyInfo.mockResolvedValue({ name: 'Fuwa Co', logo_url: null });
    window.history.pushState({}, '', '/kiosk');
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('bootstraps the session when ?t= is present, then strips it from the URL', async () => {
    window.history.pushState({}, '', '/kiosk?t=abc123');
    bootstrapKioskSession.mockResolvedValue({});
    render(<Kiosk />);
    await waitFor(() => expect(bootstrapKioskSession).toHaveBeenCalledWith('abc123'));
    await waitFor(() => expect(window.location.search).toBe(''));
  });

  it('polls recent-events every 5 seconds and renders the feed', async () => {
    render(<Kiosk />);
    await waitFor(() => expect(getRecentEvents).toHaveBeenCalledTimes(1));
    expect(await screen.findByText('Nguyen Van A')).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(5000);
    });
    await waitFor(() => expect(getRecentEvents).toHaveBeenCalledTimes(2));
  });

  it('highlights a recent-events row that carries a pending attention_note', async () => {
    getRecentEvents.mockResolvedValue([
      { employee_name: 'Nguyen Van A', photo_url: null, department: 'IT', check_in_time: '2026-07-23T01:00:00+00:00', status: 'on_time', status_label: 'Đúng giờ', verify_mode: 'face', attention_note: 'Nhắc gặp HR gấp' },
    ]);
    render(<Kiosk />);
    await screen.findByText('Nguyen Van A');
    expect(screen.getByText('Nhắc gặp HR gấp')).toBeInTheDocument();
    expect(screen.getByText('Nguyen Van A').closest('.bg-warning-tint')).not.toBeNull();
  });

  it('does not render an attention_note line for a recent-events row without one', async () => {
    render(<Kiosk />);
    await screen.findByText('Nguyen Van A');
    expect(screen.queryByText(/Nhắc |Thiếu /)).not.toBeInTheDocument();
  });

  it('shows an error screen when recent-events returns INVALID_KIOSK_TOKEN', async () => {
    getRecentEvents.mockRejectedValue({ response: { data: { error: { code: 'INVALID_KIOSK_TOKEN', message: 'Kiosk token không hợp lệ' } } } });
    render(<Kiosk />);
    expect(await screen.findByText(/Kiosk chưa được thiết lập/)).toBeInTheDocument();
  });

  it('submits the visitor registration form', async () => {
    postVisitorLog.mockResolvedValue({ id: 'v1', logged_at: '2026-07-23T09:00:00+07:00' });
    render(<Kiosk />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByRole('button', { name: 'Đăng ký khách' }));
    fireEvent.change(screen.getByLabelText('Họ tên khách'), { target: { value: 'Khach A' } });
    fireEvent.click(screen.getByRole('button', { name: 'Xác nhận' }));

    await waitFor(() => {
      expect(postVisitorLog).toHaveBeenCalledWith(expect.objectContaining({ visitor_name: 'Khach A' }));
    });
  });

  it('submits the forgot-badge manual attendance flow', async () => {
    searchKioskEmployees.mockResolvedValue([{ id: 'e1', full_name: 'Tran Van B', photo_url: null, department: 'HR' }]);
    postKioskManualAttendance.mockResolvedValue({ id: 'r1', status: 'on_time', type: 'manual' });
    render(<Kiosk />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByRole('button', { name: 'NV quên thẻ' }));
    fireEvent.change(screen.getByPlaceholderText('Tìm nhân viên...'), { target: { value: 'Tran' } });
    await screen.findByText('Tran Van B');
    fireEvent.click(screen.getByText('Tran Van B'));
    fireEvent.click(screen.getByRole('button', { name: 'Check-in' }));

    await waitFor(() => {
      expect(postKioskManualAttendance).toHaveBeenCalledWith({ employee_id: 'e1', action: 'check_in' });
    });
  });

  it('shows the attention_note in the forgot-badge result when the response carries one', async () => {
    searchKioskEmployees.mockResolvedValue([{ id: 'e1', full_name: 'Tran Van B', photo_url: null, department: 'HR' }]);
    postKioskManualAttendance.mockResolvedValue({ id: 'r1', status: 'on_time', type: 'manual', attention_note: 'Thiếu giấy tờ, nộp lại' });
    render(<Kiosk />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByRole('button', { name: 'NV quên thẻ' }));
    fireEvent.change(screen.getByPlaceholderText('Tìm nhân viên...'), { target: { value: 'Tran' } });
    await screen.findByText('Tran Van B');
    fireEvent.click(screen.getByText('Tran Van B'));
    fireEvent.click(screen.getByRole('button', { name: 'Check-in' }));

    expect(await screen.findByText('Thiếu giấy tờ, nộp lại')).toBeInTheDocument();
  });

  it('shows the company name and logo from company-info', async () => {
    getCompanyInfo.mockResolvedValue({ name: 'Fuwa Co', logo_url: '/uploads/logo.png' });
    render(<Kiosk />);
    expect(await screen.findByText('Fuwa Co')).toBeInTheDocument();
    expect(screen.getByAltText('Logo')).toHaveAttribute('src', '/uploads/logo.png');
  });

  it('falls back to "FUWA AMS" with no logo when company-info fails', async () => {
    getCompanyInfo.mockRejectedValue(new Error('network error'));
    render(<Kiosk />);
    await screen.findByText('Nguyen Van A');
    expect(screen.getByText('FUWA AMS')).toBeInTheDocument();
    expect(screen.queryByAltText('Logo')).not.toBeInTheDocument();
  });

  it('shows a live clock that updates every second', async () => {
    render(<Kiosk />);
    await screen.findByText('Nguyen Van A');
    const initial = screen.getByTestId('kiosk-clock').textContent;

    act(() => {
      vi.advanceTimersByTime(1000);
    });

    await waitFor(() => {
      expect(screen.getByTestId('kiosk-clock').textContent).not.toBe(initial);
    });
  });
});
