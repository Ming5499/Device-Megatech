import { render, screen } from '@testing-library/react';
import { describe, it, expect, beforeEach, vi } from 'vitest';

// App/router.jsx creates its `createBrowserRouter` instance as a module-level
// singleton, which resolves its initial matched route from `window.location` at
// *import* time -- before any `beforeEach` callback can run. Reset the module
// registry and import App fresh in each test, after the URL is set, so the router
// picks up the route we actually want to assert against.
describe('App', () => {
  beforeEach(() => {
    window.history.pushState({}, '', '/login');
    vi.resetModules();
  });

  it('renders the FUWA brand mark on the login route', async () => {
    const { default: App } = await import('./App');
    render(<App />);
    expect(screen.getByText('FUWA AMS')).toBeInTheDocument();
  });
});
