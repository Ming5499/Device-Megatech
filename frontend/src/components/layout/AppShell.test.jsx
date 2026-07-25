import { render, screen, fireEvent } from '@testing-library/react';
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

  it('opens the mobile nav drawer when the hamburger button is clicked, and closes it via the backdrop', () => {
    renderShell();
    expect(screen.queryByTestId('mobile-nav-backdrop')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Mở menu điều hướng' }));
    expect(screen.getByTestId('mobile-nav-backdrop')).toBeInTheDocument();
    fireEvent.click(screen.getByTestId('mobile-nav-backdrop'));
    expect(screen.queryByTestId('mobile-nav-backdrop')).not.toBeInTheDocument();
  });

  it('closes the mobile nav drawer after a nav item inside it is selected', () => {
    renderShell();
    fireEvent.click(screen.getByRole('button', { name: 'Mở menu điều hướng' }));
    const navMatches = screen.getAllByText('Tổng quan');
    fireEvent.click(navMatches[navMatches.length - 1]);
    expect(screen.queryByTestId('mobile-nav-backdrop')).not.toBeInTheDocument();
  });
});
