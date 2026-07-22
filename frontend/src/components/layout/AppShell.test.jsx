import { render, screen } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router-dom';
import { describe, it, expect, beforeEach } from 'vitest';
import AppShell from './AppShell';
import { useAuthStore } from '../../store/authStore';

function renderShell() {
  const router = createMemoryRouter(
    [{ element: <AppShell />, children: [{ path: '/dashboard', element: <div>Nội dung trang</div> }] }],
    { initialEntries: ['/dashboard'] }
  );
  return render(<RouterProvider router={router} />);
}

describe('AppShell', () => {
  beforeEach(() => {
    useAuthStore.setState({ user: { id: '1', full_name: 'Nguyen Van A', role: 'HR' }, accessToken: 'tok' });
  });

  it('renders the sidebar nav and the active page content', () => {
    renderShell();
    expect(screen.getByText('Tổng quan')).toBeInTheDocument();
    expect(screen.getByText('Nội dung trang')).toBeInTheDocument();
    expect(screen.getByText(/Nguyen Van A/)).toBeInTheDocument();
  });
});
