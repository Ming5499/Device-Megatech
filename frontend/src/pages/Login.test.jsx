import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Login from './Login';
import { useAuthStore } from '../store/authStore';

vi.mock('../api/auth', () => ({
  login: vi.fn(),
}));

import { login } from '../api/auth';

describe('Login', () => {
  beforeEach(() => {
    useAuthStore.setState({ user: null, accessToken: null });
    vi.clearAllMocks();
  });

  it('stores the session on success', async () => {
    login.mockResolvedValue({
      user: { id: '1', full_name: 'Test User', email: 'a@b.com', role: 'HR' },
      access_token: 'tok123',
    });

    render(
      <MemoryRouter>
        <Login />
      </MemoryRouter>
    );

    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'a@b.com' } });
    fireEvent.change(screen.getByLabelText('Mật khẩu'), { target: { value: 'secret123' } });
    fireEvent.click(screen.getByRole('button', { name: /đăng nhập/i }));

    await waitFor(() => {
      expect(useAuthStore.getState().accessToken).toBe('tok123');
    });
    expect(login).toHaveBeenCalledWith('a@b.com', 'secret123');
  });

  it('shows the backend error message on failure', async () => {
    login.mockRejectedValue({
      response: { data: { error: { code: 'INVALID_CREDENTIALS', message: 'Email hoặc mật khẩu không đúng' } } },
    });

    render(
      <MemoryRouter>
        <Login />
      </MemoryRouter>
    );

    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'a@b.com' } });
    fireEvent.change(screen.getByLabelText('Mật khẩu'), { target: { value: 'wrong' } });
    fireEvent.click(screen.getByRole('button', { name: /đăng nhập/i }));

    expect(await screen.findByText('Email hoặc mật khẩu không đúng')).toBeInTheDocument();
  });
});
