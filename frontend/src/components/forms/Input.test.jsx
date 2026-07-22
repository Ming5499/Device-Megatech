import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import Input from './Input';

describe('Input', () => {
  it('associates the label and reports changes', () => {
    const onChange = vi.fn();
    render(<Input label="Họ tên" value="" onChange={onChange} />);
    fireEvent.change(screen.getByLabelText('Họ tên'), { target: { value: 'Nguyen Van A' } });
    expect(onChange).toHaveBeenCalledTimes(1);
  });
});
