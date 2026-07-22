import '@testing-library/jest-dom';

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
