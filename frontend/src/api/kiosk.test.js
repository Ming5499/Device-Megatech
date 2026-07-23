import { describe, it, expect, vi, beforeEach } from 'vitest';

const { kioskInstanceGet, kioskInstancePost, sharedApiGet, sharedApiPost } = vi.hoisted(() => ({
  kioskInstanceGet: vi.fn().mockResolvedValue({ data: { data: {} } }),
  kioskInstancePost: vi.fn().mockResolvedValue({ data: { data: {} } }),
  sharedApiGet: vi.fn(),
  sharedApiPost: vi.fn(),
}));

vi.mock('axios', () => ({
  default: { create: vi.fn(() => ({ get: kioskInstanceGet, post: kioskInstancePost })) },
}));
vi.mock('./client', () => ({ api: { get: sharedApiGet, post: sharedApiPost } }));

import axios from 'axios';
import {
  bootstrapKioskSession, getRecentEvents, searchKioskEmployees, postVisitorLog, postKioskManualAttendance,
} from './kiosk';

describe('kiosk api client', () => {
  // Deliberately NOT vi.clearAllMocks(): kiosk.js's `axios.create(...)` call
  // happens exactly once, at module-import time (top-level, before any test
  // or beforeEach runs, since ES modules are cached singletons) — clearing
  // ALL mocks here would wipe that one-time call record before the first
  // test ever gets to assert on it. Clear only the per-call mocks that
  // individual tests actually invoke.
  beforeEach(() => {
    kioskInstanceGet.mockClear();
    kioskInstancePost.mockClear();
    sharedApiGet.mockClear();
    sharedApiPost.mockClear();
  });

  it('creates its own axios instance with withCredentials, not the shared JWT client', () => {
    expect(axios.create).toHaveBeenCalledWith(expect.objectContaining({ withCredentials: true }));
  });

  it('never routes any call through the shared JWT-authenticated api client', async () => {
    await bootstrapKioskSession('t');
    await getRecentEvents();
    await searchKioskEmployees('q');
    await postVisitorLog({});
    await postKioskManualAttendance({});

    expect(sharedApiGet).not.toHaveBeenCalled();
    expect(sharedApiPost).not.toHaveBeenCalled();
    expect(kioskInstanceGet).toHaveBeenCalled();
    expect(kioskInstancePost).toHaveBeenCalled();
  });
});
