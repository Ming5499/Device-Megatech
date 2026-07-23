import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import DayChip from './DayChip';

describe('DayChip', () => {
  it('calls onClick and reflects active state via styling class', () => {
    const onClick = vi.fn();
    render(<DayChip label="T2" active onClick={onClick} />);
    const chip = screen.getByRole('button', { name: 'T2' });
    fireEvent.click(chip);
    expect(onClick).toHaveBeenCalledTimes(1);
    expect(chip.className).toContain('bg-primary-tint-strong');
  });

  it('renders as disabled when the disabled prop is set', () => {
    const onClick = vi.fn();
    render(<DayChip label="T3" active={false} onClick={onClick} disabled />);
    expect(screen.getByRole('button', { name: 'T3' })).toBeDisabled();
  });
});
