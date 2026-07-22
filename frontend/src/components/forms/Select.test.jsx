import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import Select from './Select';

describe('Select', () => {
  it('renders all options and associates the label', () => {
    render(
      <Select
        label="Phòng ban"
        value="all"
        onChange={() => {}}
        options={[{ value: 'all', label: 'Tất cả' }, { value: 'it', label: 'IT' }]}
      />
    );
    expect(screen.getByLabelText('Phòng ban')).toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'IT' })).toBeInTheDocument();
  });
});
