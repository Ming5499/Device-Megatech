import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { LayoutDashboard } from 'lucide-react';
import SidebarNav from './SidebarNav';

describe('SidebarNav', () => {
  it('renders items and calls onSelect with the clicked id', () => {
    const onSelect = vi.fn();
    render(
      <SidebarNav
        items={[{ id: '/dashboard', label: 'Tổng quan', icon: LayoutDashboard }]}
        activeId="/dashboard"
        onSelect={onSelect}
        userLine="Nguyen Van A · HR"
      />
    );
    expect(screen.getByText('Nguyen Van A · HR')).toBeInTheDocument();
    fireEvent.click(screen.getByText('Tổng quan'));
    expect(onSelect).toHaveBeenCalledWith('/dashboard');
  });
});
