import { render } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import ProgressBar from './ProgressBar';

describe('ProgressBar', () => {
  it('sets the fill width from value', () => {
    const { container } = render(<ProgressBar value={42} />);
    const fill = container.querySelector('div > div');
    expect(fill.style.width).toBe('42%');
  });
});
