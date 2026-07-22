import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import Checkbox from './Checkbox';

describe('Checkbox', () => {
  it('toggles via label click', () => {
    const onChange = vi.fn();
    render(<Checkbox label="Ca mặc định" checked={false} onChange={onChange} />);
    fireEvent.click(screen.getByLabelText('Ca mặc định'));
    expect(onChange).toHaveBeenCalledTimes(1);
  });
});
