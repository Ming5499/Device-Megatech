import { render } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import ProgressBar from './ProgressBar';

describe('ProgressBar', () => {
  it('renders a track containing a fill sized to value, with the tone color on the fill', () => {
    const { container } = render(<ProgressBar value={42} tone="danger" />);
    const track = container.firstChild;
    expect(track.className).toContain('bg-surface-sunken');
    const fill = track.firstChild;
    expect(fill.style.width).toBe('42%');
    expect(fill.className).toContain('bg-danger');
    expect(track).not.toBe(fill);
  });
});
