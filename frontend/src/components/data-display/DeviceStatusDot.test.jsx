import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import DeviceStatusDot from './DeviceStatusDot';

describe('DeviceStatusDot', () => {
  it('shows Online in success color when online', () => {
    render(<DeviceStatusDot online />);
    expect(screen.getByText('Online').className).toContain('text-success');
  });

  it('shows Offline in danger color when offline', () => {
    render(<DeviceStatusDot online={false} />);
    expect(screen.getByText('Offline').className).toContain('text-danger');
  });
});
