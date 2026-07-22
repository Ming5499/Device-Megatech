import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import Toast from './Toast';

describe('Toast', () => {
  it('shows the message and toggles visibility class', () => {
    const { rerender } = render(<Toast message="Đã lưu" visible={false} />);
    expect(screen.getByText('Đã lưu').className).toContain('opacity-0');
    rerender(<Toast message="Đã lưu" visible />);
    expect(screen.getByText('Đã lưu').className).toContain('opacity-100');
  });
});
