import { render, screen } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router-dom';
import { describe, it, expect, beforeEach } from 'vitest';
import ProtectedRoute from './ProtectedRoute';
import { useAuthStore } from '../store/authStore';

function renderWithRouter(initialPath) {
  const router = createMemoryRouter(
    [
      { path: '/login', element: <div>Trang đăng nhập</div> },
      { element: <ProtectedRoute />, children: [{ path: '/secret', element: <div>Nội dung bảo mật</div> }] },
    ],
    { initialEntries: [initialPath] }
  );
  return render(<RouterProvider router={router} />);
}

describe('ProtectedRoute', () => {
  beforeEach(() => {
    useAuthStore.setState({ user: null, accessToken: null });
  });

  it('redirects to /login when there is no access token', () => {
    renderWithRouter('/secret');
    expect(screen.getByText('Trang đăng nhập')).toBeInTheDocument();
  });

  it('renders the protected content when authenticated', () => {
    useAuthStore.setState({ user: { id: '1', full_name: 'A', role: 'HR' }, accessToken: 'tok' });
    renderWithRouter('/secret');
    expect(screen.getByText('Nội dung bảo mật')).toBeInTheDocument();
  });
});
