import { renderHook, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { useShifts } from './useShifts';

vi.mock('../api/shifts', () => ({
  getShifts: vi.fn(),
}));

import { getShifts } from '../api/shifts';

describe('useShifts', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('loads shifts on mount', async () => {
    getShifts.mockResolvedValue([{ id: '1', name: 'Ca hành chính' }]);
    const { result } = renderHook(() => useShifts());
    expect(result.current.loading).toBe(true);
    await waitFor(() => expect(result.current.loading).toBe(false));
    expect(result.current.shifts).toEqual([{ id: '1', name: 'Ca hành chính' }]);
  });
});
