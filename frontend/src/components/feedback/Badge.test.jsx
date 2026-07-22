import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import Badge from './Badge';

describe('Badge', () => {
  it('renders children with the tone class', () => {
    render(<Badge tone="danger">Vắng</Badge>);
    expect(screen.getByText('Vắng').className).toContain('bg-danger-tint');
  });
});
