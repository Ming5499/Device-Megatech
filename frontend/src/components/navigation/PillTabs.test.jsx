import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import PillTabs from './PillTabs';

describe('PillTabs', () => {
  it('renders tabs and calls onSelect with the clicked id', () => {
    const onSelect = vi.fn();
    render(
      <PillTabs
        tabs={[{ id: 'shifts', label: 'Ca làm' }, { id: 'departments', label: 'Phòng ban' }]}
        activeId="shifts"
        onSelect={onSelect}
      />
    );
    fireEvent.click(screen.getByText('Phòng ban'));
    expect(onSelect).toHaveBeenCalledWith('departments');
  });
});
