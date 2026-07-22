import { describe, it, expect, beforeEach } from 'vitest';
import { useAuthStore } from './authStore';

describe('useAuthStore', () => {
  beforeEach(() => {
    useAuthStore.setState({ user: null, accessToken: null });
  });

  it('starts with no session', () => {
    const state = useAuthStore.getState();
    expect(state.user).toBeNull();
    expect(state.accessToken).toBeNull();
  });

  it('setSession stores user and token', () => {
    useAuthStore.getState().setSession({ id: '1', full_name: 'A', role: 'HR' }, 'tok');
    const state = useAuthStore.getState();
    expect(state.user.full_name).toBe('A');
    expect(state.accessToken).toBe('tok');
  });

  it('logout clears session', () => {
    useAuthStore.getState().setSession({ id: '1', full_name: 'A', role: 'HR' }, 'tok');
    useAuthStore.getState().logout();
    const state = useAuthStore.getState();
    expect(state.user).toBeNull();
    expect(state.accessToken).toBeNull();
  });
});
