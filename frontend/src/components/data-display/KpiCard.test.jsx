import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import KpiCard from './KpiCard';

describe('KpiCard', () => {
  it('renders label, value and sub text', () => {
    render(<KpiCard label="Tổng nhân viên" value="42" sub="+2 tuần này" />);
    expect(screen.getByText('Tổng nhân viên')).toBeInTheDocument();
    expect(screen.getByText('42')).toBeInTheDocument();
    expect(screen.getByText('+2 tuần này')).toBeInTheDocument();
  });
});
