import '@testing-library/jest-dom';
import { vi } from 'vitest';

// @testing-library/dom's `waitFor`/`findBy*` only drive fake-timer polling
// (advancing timers itself in a loop, wrapped in React's `act`) when a global
// `jest` object is present — it feature-detects fake timers via `typeof jest
// !== 'undefined'` and then calls `jest.advanceTimersByTime(...)`. Vitest
// (even with `test.globals: true`) never defines a `jest` global, so without
// this shim any test combining `vi.useFakeTimers()` with `waitFor`/`findBy*`
// hangs until the real-timers fallback path times out, since that path
// polls via a `setInterval` that is itself faked and never manually
// advanced. See https://github.com/testing-library/dom-testing-library/issues/830
// and https://github.com/testing-library/dom-testing-library/blob/main/src/wait-for.js
globalThis.jest = { advanceTimersByTime: (...args) => vi.advanceTimersByTime(...args) };

// Workaround for a Vitest 2.x + Node 24 + jsdom incompatibility (fixed upstream in
// Vitest 4: https://github.com/vitest-dev/vitest/issues/8374). jsdom defines its own
// AbortController/AbortSignal, which shadow Node's globals inside the jsdom test
// environment, but Node 24's native Request/fetch only accept its own AbortSignal
// instances. react-router-dom's data router (RouterProvider/createMemoryRouter)
// constructs a Request with a jsdom-flavored signal on every navigation, which
// throws "TypeError: RequestInit: Expected signal (...) to be an instance of
// AbortSignal." Strip the incompatible signal before constructing Request so
// navigation doesn't crash in tests; no real network call relies on it here.
const NativeRequest = globalThis.Request;
if (NativeRequest) {
  function PatchedRequest(input, init) {
    if (init && 'signal' in init) {
      const { signal, ...rest } = init;
      return new NativeRequest(input, rest);
    }
    return new NativeRequest(input, init);
  }
  PatchedRequest.prototype = NativeRequest.prototype;
  globalThis.Request = PatchedRequest;
}
