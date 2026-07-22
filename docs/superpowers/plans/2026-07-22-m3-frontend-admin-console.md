# M3-Frontend Admin Console Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the React admin console (DIRECTOR/HR) consuming the M1+M2+M3 backend APIs: dashboard, calendar, daily attendance log, employees, organization (shifts/departments/offices), devices.

**Architecture:** New `frontend/` app (Vite + React 18, plain JS/JSX — no TypeScript, matching the existing FUWA Design System reference components). Component library ported from `docs/FUWA Design System/components/*.jsx` onto Tailwind CSS. Zustand for auth session only; plain Axios + custom hooks per resource for data (no query-cache library). React Router v6 with an `AppShell` layout route wrapping all authenticated pages.

**Tech Stack:** React 18, Vite 5, Tailwind CSS 3, Zustand 4, React Router 6, Axios 1, Vitest + React Testing Library, lucide-react (icons).

## Global Constraints

- No TypeScript — plain `.jsx`, matching `docs/FUWA Design System/components/*.jsx`.
- No TanStack Query — plain Axios + one custom hook per resource (`useX() { data, loading, error, refetch }`).
- Access token lives in-memory in the Zustand `authStore`, never `localStorage`. Refresh token is an HttpOnly cookie the browser sends automatically (`withCredentials: true`); the frontend JS never reads or writes it directly.
- Every Tailwind color/radius/shadow/font value must match `docs/FUWA Design System/tokens/*.css` exactly (see Task 1's `tailwind.config.js` for the mapping — later tasks reference the class names it defines, not raw hex values).
- API field names/shapes are ground truth from `backend/app/schemas/*.py` and the response dicts in `backend/app/services/attendance_service.py` / `dashboard_service.py` — never invent a field name.
- DIRECTOR/HR only in this build. No EMPLOYEE self-service UI, no `/kiosk`, no Docker/Nginx wiring (dev via `npm run dev` against a locally running backend).
- Devices page: only "Device List" and "Device Logs" sub-tabs — no Device Health / Sync Center / Firmware / License (no backend endpoint exists for these; do not build dead UI).
- Vietnamese UI copy, sentence case, no emoji as functional icons (use `lucide-react`).
- `datetime-local` input values must be converted with `new Date(value).toISOString()` before sending to the backend — the backend's `AttendanceEditRequest`/`AttendanceManualCreate` validators reject offset-naive datetimes (422), and `toISOString()` always produces a UTC-offset ISO string.

---

# File Structure

```
backend/
  app/
    core/config.py                       # MODIFIED — add frontend_origin setting
    main.py                              # MODIFIED — add CORSMiddleware
  .env.example                           # MODIFIED — add FRONTEND_ORIGIN
  tests/test_health.py                   # MODIFIED — CORS header test

frontend/
  .env.example
  index.html
  package.json
  vite.config.js
  tailwind.config.js
  postcss.config.js
  src/
    main.jsx
    App.jsx
    index.css
    router.jsx
    test/setup.js
    api/
      client.js                          # axios instance + interceptors
      auth.js                            # login/logout
      dashboard.js
      attendance.js                      # calendar/detail/patch (Task 10), daily/manual (Task 11)
      shifts.js / departments.js / offices.js   # Task 8
      employees.js                       # Task 9
      devices.js                         # Task 12
    store/
      authStore.js
    hooks/
      useDashboardSummary.js             # Task 7
      useShifts.js / useDepartments.js / useOffices.js   # Task 8
      useEmployees.js                    # Task 9
      useAttendanceCalendar.js           # Task 10
      useAttendanceDaily.js              # Task 11
      useDevices.js                      # Task 12
    components/
      ProtectedRoute.jsx                 # Task 2
      layout/AppShell.jsx                # Task 6
      forms/{Button,Input,Select,Checkbox,DayChip}.jsx        # Task 3
      feedback/{Badge,ProgressBar,Toast}.jsx                  # Task 4
      data-display/{Card,KpiCard,Table,DeviceStatusDot}.jsx   # Task 5
      navigation/{SidebarNav,PillTabs}.jsx                    # Task 6
      overlays/Modal.jsx                 # Task 6
    pages/
      Login.jsx                          # Task 2
      Dashboard.jsx                      # Task 7
      organization/{ShiftsPanel,DepartmentsPanel,OfficesPanel}.jsx  # Task 8
      Organization.jsx                   # Task 8
      Employees.jsx                      # Task 9
      Calendar.jsx                       # Task 10
      AttendanceDaily.jsx                # Task 11
      Devices.jsx                        # Task 12
```

**Task order note:** Organization (Task 8) and Employees (Task 9) come *before* Calendar (Task 10) and Attendance Daily (Task 11) — Calendar/Daily's filter dropdowns and Attendance Daily's manual-entry form need `useDepartments`/`useShifts`/`useEmployees`, which don't exist until Tasks 8-9 create them.

---

# Task 1: Vite + React + Tailwind scaffold, tokens → Tailwind theme, Vitest setup

**Files:**
- Create: `frontend/package.json`, `frontend/vite.config.js`, `frontend/tailwind.config.js`, `frontend/postcss.config.js`, `frontend/index.html`, `frontend/.gitignore`, `frontend/.env.example`
- Create: `frontend/src/main.jsx`, `frontend/src/App.jsx`, `frontend/src/index.css`, `frontend/src/test/setup.js`
- Test: `frontend/src/App.test.jsx`

**Interfaces:**
- Produces: Tailwind theme keys every later task's `className` strings rely on — `colors.primary{,-hover,-active,-tint,-tint-strong}`, `colors.secondary{,-hover,-tint}`, `colors.accent`, `colors.success{,-tint}`, `colors.warning{,-tint}`, `colors.danger{,-hover,-tint}`, `colors.info{,-tint}`, `colors.ink.{900,800,600,400,300}`, `colors.surface{,-sunken,-app}`, `colors.line{,-strong}`; `borderRadius.{sm,md,lg,xl,2xl,pill}`; `boxShadow.{xs,sm,md,lg,focus}`; `fontFamily.{display,body,mono}`; `width.sidebar` (264px); `maxWidth.content` (1400px).

- [ ] **Step 1: Create `frontend/package.json`**

```json
{
  "name": "fuwa-ams-frontend",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "test": "vitest run",
    "test:watch": "vitest"
  },
  "dependencies": {
    "axios": "^1.7.7",
    "lucide-react": "^0.454.0",
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "react-router-dom": "^6.27.0",
    "zustand": "^4.5.5"
  },
  "devDependencies": {
    "@testing-library/jest-dom": "^6.6.2",
    "@testing-library/react": "^16.0.1",
    "@vitejs/plugin-react": "^4.3.3",
    "autoprefixer": "^10.4.20",
    "jsdom": "^25.0.1",
    "postcss": "^8.4.47",
    "tailwindcss": "^3.4.14",
    "vite": "^5.4.10",
    "vitest": "^2.1.4"
  }
}
```

- [ ] **Step 2: Run `cd frontend && npm install`**

Expected: installs cleanly, creates `frontend/node_modules` and `frontend/package-lock.json`.

- [ ] **Step 3: Create `frontend/.gitignore`**

```
node_modules
dist
.env
```

- [ ] **Step 4: Create `frontend/.env.example`**

```
VITE_API_BASE_URL=http://localhost:8000
```

- [ ] **Step 5: Create `frontend/vite.config.js`**

```js
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    setupFiles: './src/test/setup.js',
    globals: true,
  },
});
```

- [ ] **Step 6: Create `frontend/tailwind.config.js`**

Every value below is copied from `docs/FUWA Design System/tokens/{colors,typography,spacing,effects}.css`.

```js
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        primary: { DEFAULT: '#2E7D32', hover: '#256B29', active: '#1B4E20', tint: '#F1F9F1', 'tint-strong': '#E4F3E5' },
        secondary: { DEFAULT: '#F9A825', hover: '#D89A1E', tint: '#FEF6DC' },
        accent: '#66BB6A',
        success: { DEFAULT: '#43A047', tint: '#E4F3E5' },
        warning: { DEFAULT: '#FBC02D', tint: '#FEF6DC' },
        danger: { DEFAULT: '#E53935', hover: '#B7231C', tint: '#FDE7E6' },
        info: { DEFAULT: '#2563EB', tint: '#E4EEFC' },
        ink: { 900: '#1A2226', 800: '#263238', 600: '#4B5B60', 400: '#78868B', 300: '#9FADB2' },
        surface: { DEFAULT: '#FFFFFF', sunken: '#EEF2F0', app: '#F7F9F8' },
        line: { DEFAULT: '#E5E7EB', strong: '#CBD3D6' },
      },
      borderRadius: { sm: '6px', md: '8px', lg: '10px', xl: '12px', '2xl': '16px', pill: '100px' },
      boxShadow: {
        xs: '0 1px 2px rgba(26,34,38,0.05)',
        sm: '0 2px 6px rgba(26,34,38,0.06)',
        md: '0 8px 20px rgba(26,34,38,0.08)',
        lg: '0 16px 40px rgba(26,34,38,0.12)',
        focus: '0 0 0 3px rgba(46,125,50,0.18)',
      },
      fontFamily: {
        display: ['"Plus Jakarta Sans"', 'Inter', 'sans-serif'],
        body: ['Inter', '"Plus Jakarta Sans"', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'monospace'],
      },
      width: { sidebar: '264px' },
      maxWidth: { content: '1400px' },
    },
  },
  plugins: [],
};
```

Note: Tailwind's default spacing scale (1=4px, 2=8px, 3=12px, 4=16px, 5=20px, 6=24px, 8=32px, 10=40px, 12=48px, 16=64px, 20=80px) already matches `tokens/spacing.css`'s `--space-*` exactly — no spacing extension needed.

- [ ] **Step 7: Create `frontend/postcss.config.js`**

```js
export default {
  plugins: { tailwindcss: {}, autoprefixer: {} },
};
```

- [ ] **Step 8: Create `frontend/src/index.css`**

```css
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');
@tailwind base;
@tailwind components;
@tailwind utilities;

body {
  background-color: #F7F9F8;
  color: #263238;
  font-family: 'Inter', 'Plus Jakarta Sans', sans-serif;
}
```

- [ ] **Step 9: Create `frontend/index.html`**

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>FUWA AMS</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.jsx"></script>
  </body>
</html>
```

- [ ] **Step 10: Create `frontend/src/main.jsx`**

```jsx
import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import './index.css';

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
```

- [ ] **Step 11: Create `frontend/src/test/setup.js`**

```js
import '@testing-library/jest-dom';
```

- [ ] **Step 12: Write the failing test — create `frontend/src/App.test.jsx`**

```jsx
import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import App from './App';

describe('App', () => {
  it('renders the FUWA brand mark', () => {
    render(<App />);
    expect(screen.getByText('FUWA AMS')).toBeInTheDocument();
  });
});
```

- [ ] **Step 13: Run test to verify it fails**

Run: `cd frontend && npm run test`
Expected: FAIL — `Cannot find module './App'` (App.jsx doesn't exist yet)

- [ ] **Step 14: Create `frontend/src/App.jsx`**

```jsx
function App() {
  return (
    <div className="min-h-screen bg-surface-app flex items-center justify-center">
      <div className="text-2xl font-display font-extrabold text-primary">FUWA AMS</div>
    </div>
  );
}

export default App;
```

- [ ] **Step 15: Run test to verify it passes**

Run: `cd frontend && npm run test`
Expected: 1 passed

- [ ] **Step 16: Commit**

```bash
git add frontend/
git commit -m "chore: scaffold Vite + React + Tailwind + Vitest frontend"
```

---

# Task 2: Backend CORS + Axios client + authStore + Login page + ProtectedRoute

**Gap found while planning:** `backend/app/main.py` has no CORS middleware at all — every request from the Vite dev server (a different origin than the backend) will be blocked by the browser, and the HttpOnly refresh cookie won't be sent/set cross-origin without `Access-Control-Allow-Credentials` + an explicit (non-wildcard) allowed origin. This is a required fix, not a design choice — folded into this task since nothing else in this plan can be tested end-to-end without it.

**Files:**
- Modify: `backend/app/core/config.py` (add `frontend_origin` setting)
- Modify: `backend/app/main.py` (add `CORSMiddleware`)
- Modify: `backend/.env.example` (add `FRONTEND_ORIGIN`)
- Modify: `backend/tests/test_health.py` (CORS header test)
- Create: `frontend/src/api/client.js`, `frontend/src/api/auth.js`
- Create: `frontend/src/store/authStore.js`
- Create: `frontend/src/components/ProtectedRoute.jsx`
- Create: `frontend/src/pages/Login.jsx`
- Create: `frontend/src/router.jsx`
- Modify: `frontend/src/App.jsx` (replace placeholder with `RouterProvider`)
- Test: `frontend/src/store/authStore.test.js`, `frontend/src/pages/Login.test.jsx`, `frontend/src/components/ProtectedRoute.test.jsx`

**Interfaces:**
- Produces: `useAuthStore` (Zustand) — state `{ user, accessToken }`, actions `setSession(user, accessToken)`, `setAccessToken(token)`, `logout()`. Every later task that needs the current role/user reads this store.
- Produces: `api` (default export from `frontend/src/api/client.js`) — pre-configured Axios instance (`baseURL`, `withCredentials: true`, request/response interceptors). Every `api/*.js` module in later tasks imports `{ api }` from `./client`.
- Produces: `login(email, password) -> { user, access_token }`, `logout()` from `frontend/src/api/auth.js`.
- Consumes: `POST /api/auth/login`, `POST /api/auth/refresh`, `POST /api/auth/logout` (all already exist, `backend/app/api/auth.py`).

- [ ] **Step 1: Write the failing backend test — append to `backend/tests/test_health.py`**

```python
@pytest.mark.asyncio
async def test_cors_allows_frontend_origin(client):
    response = await client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert response.headers.get("access-control-allow-credentials") == "true"
```

(If `test_health.py` doesn't already import `pytest`, add `import pytest` at the top.)

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_health.py -k cors -v`
Expected: FAIL — no `access-control-allow-origin` header present

- [ ] **Step 3: Add `frontend_origin` to `backend/app/core/config.py`**

```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    test_database_url: str = ""
    redis_url: str = "redis://redis:6379/0"
    secret_key: str
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    app_env: str = "development"
    debug: bool = False
    frontend_origin: str = "http://localhost:5173"
```

- [ ] **Step 4: Add `CORSMiddleware` to `backend/app/main.py`**

Add the import alongside the existing FastAPI imports, and `from app.core.config import settings`; add the middleware registration immediately after `app = FastAPI(title="Fuwa AMS API")`:

```python
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

- [ ] **Step 5: Add `FRONTEND_ORIGIN` to `backend/.env.example`**

```
FRONTEND_ORIGIN=http://localhost:5173
```

- [ ] **Step 6: Run test to verify it passes**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_health.py -v`
Expected: all passing, including `test_cors_allows_frontend_origin`

- [ ] **Step 7: Commit the backend change**

```bash
git add backend/app/core/config.py backend/app/main.py backend/.env.example backend/tests/test_health.py
git commit -m "fix: add CORS middleware for frontend dev origin (M3-frontend gap)"
```

- [ ] **Step 8: Create `frontend/src/store/authStore.js`**

```js
import { create } from 'zustand';

export const useAuthStore = create((set) => ({
  user: null,
  accessToken: null,
  setSession: (user, accessToken) => set({ user, accessToken }),
  setAccessToken: (accessToken) => set({ accessToken }),
  logout: () => set({ user: null, accessToken: null }),
}));
```

- [ ] **Step 9: Write the failing test — create `frontend/src/store/authStore.test.js`**

```js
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
```

- [ ] **Step 10: Run test to verify it passes**

Run: `cd frontend && npm run test -- authStore`
Expected: 3 passed (authStore.js already written in Step 8, so this confirms it — no separate RED step needed for this file since it's pure state, written together with its test target)

- [ ] **Step 11: Create `frontend/src/api/client.js`**

```js
import axios from 'axios';
import { useAuthStore } from '../store/authStore';

const baseURL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

export const api = axios.create({ baseURL, withCredentials: true });

api.interceptors.request.use((config) => {
  const token = useAuthStore.getState().accessToken;
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

let refreshPromise = null;

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    if (error.response?.status === 401 && original && !original._retry) {
      original._retry = true;
      try {
        if (!refreshPromise) {
          refreshPromise = axios
            .post(`${baseURL}/api/auth/refresh`, {}, { withCredentials: true })
            .finally(() => {
              refreshPromise = null;
            });
        }
        const { data } = await refreshPromise;
        useAuthStore.getState().setAccessToken(data.data.access_token);
        original.headers.Authorization = `Bearer ${data.data.access_token}`;
        return api(original);
      } catch (refreshError) {
        useAuthStore.getState().logout();
        window.location.href = '/login';
        return Promise.reject(refreshError);
      }
    }
    return Promise.reject(error);
  }
);
```

- [ ] **Step 12: Create `frontend/src/api/auth.js`**

```js
import { api } from './client';

export async function login(email, password) {
  const { data } = await api.post('/api/auth/login', { email, password });
  return data.data;
}

export async function logout() {
  await api.post('/api/auth/logout');
}
```

- [ ] **Step 13: Write the failing test — create `frontend/src/pages/Login.test.jsx`**

```jsx
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Login from './Login';
import { useAuthStore } from '../store/authStore';

vi.mock('../api/auth', () => ({
  login: vi.fn(),
}));

import { login } from '../api/auth';

describe('Login', () => {
  beforeEach(() => {
    useAuthStore.setState({ user: null, accessToken: null });
    vi.clearAllMocks();
  });

  it('stores the session on success', async () => {
    login.mockResolvedValue({
      user: { id: '1', full_name: 'Test User', email: 'a@b.com', role: 'HR' },
      access_token: 'tok123',
    });

    render(
      <MemoryRouter>
        <Login />
      </MemoryRouter>
    );

    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'a@b.com' } });
    fireEvent.change(screen.getByLabelText('Mật khẩu'), { target: { value: 'secret123' } });
    fireEvent.click(screen.getByRole('button', { name: /đăng nhập/i }));

    await waitFor(() => {
      expect(useAuthStore.getState().accessToken).toBe('tok123');
    });
    expect(login).toHaveBeenCalledWith('a@b.com', 'secret123');
  });

  it('shows the backend error message on failure', async () => {
    login.mockRejectedValue({
      response: { data: { error: { code: 'INVALID_CREDENTIALS', message: 'Email hoặc mật khẩu không đúng' } } },
    });

    render(
      <MemoryRouter>
        <Login />
      </MemoryRouter>
    );

    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'a@b.com' } });
    fireEvent.change(screen.getByLabelText('Mật khẩu'), { target: { value: 'wrong' } });
    fireEvent.click(screen.getByRole('button', { name: /đăng nhập/i }));

    expect(await screen.findByText('Email hoặc mật khẩu không đúng')).toBeInTheDocument();
  });
});
```

- [ ] **Step 14: Run test to verify it fails**

Run: `cd frontend && npm run test -- Login`
Expected: FAIL — `Cannot find module './Login'`

- [ ] **Step 15: Create `frontend/src/pages/Login.jsx`**

```jsx
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { login } from '../api/auth';
import { useAuthStore } from '../store/authStore';

function Login() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const setSession = useAuthStore((s) => s.setSession);
  const navigate = useNavigate();

  async function handleSubmit(e) {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const data = await login(email, password);
      setSession(data.user, data.access_token);
      navigate('/dashboard');
    } catch (err) {
      setError(err.response?.data?.error?.message || 'Đăng nhập thất bại, vui lòng thử lại');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-surface-app flex items-center justify-center">
      <form onSubmit={handleSubmit} className="bg-surface border border-line rounded-2xl shadow-md p-8 w-full max-w-sm flex flex-col gap-5">
        <div className="text-center mb-2">
          <div className="text-2xl font-display font-extrabold text-primary">FUWA AMS</div>
          <div className="text-sm text-ink-400 mt-1">Đăng nhập quản trị</div>
        </div>
        <label className="flex flex-col gap-1.5">
          <span className="text-xs font-semibold text-ink-400">Email</span>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="px-3 py-2.5 rounded-lg border border-line text-sm outline-none focus:border-primary focus:shadow-focus"
          />
        </label>
        <label className="flex flex-col gap-1.5">
          <span className="text-xs font-semibold text-ink-400">Mật khẩu</span>
          <input
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="px-3 py-2.5 rounded-lg border border-line text-sm outline-none focus:border-primary focus:shadow-focus"
          />
        </label>
        {error && <div className="text-sm text-danger">{error}</div>}
        <button
          type="submit"
          disabled={loading}
          className="bg-primary hover:bg-primary-hover disabled:bg-surface-sunken disabled:text-ink-400 text-white font-semibold text-sm rounded-lg py-2.5 shadow-sm transition-colors"
        >
          {loading ? 'Đang đăng nhập...' : 'Đăng nhập'}
        </button>
      </form>
    </div>
  );
}

export default Login;
```

- [ ] **Step 16: Run test to verify it passes**

Run: `cd frontend && npm run test -- Login`
Expected: 2 passed

- [ ] **Step 17: Create `frontend/src/components/ProtectedRoute.jsx`**

```jsx
import { Navigate, Outlet } from 'react-router-dom';
import { useAuthStore } from '../store/authStore';

function ProtectedRoute() {
  const accessToken = useAuthStore((s) => s.accessToken);
  if (!accessToken) {
    return <Navigate to="/login" replace />;
  }
  return <Outlet />;
}

export default ProtectedRoute;
```

- [ ] **Step 18: Write the failing test — create `frontend/src/components/ProtectedRoute.test.jsx`**

```jsx
import { render, screen } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router-dom';
import { describe, it, expect, beforeEach } from 'vitest';
import ProtectedRoute from './ProtectedRoute';
import { useAuthStore } from '../store/authStore';

function renderWithRouter(initialPath) {
  const router = createMemoryRouter(
    [
      { path: '/login', element: <div>Trang đăng nhập</div> },
      { element: <ProtectedRoute />, children: [{ path: '/secret', element: <div>Nội dung bảo mật</div> }] },
    ],
    { initialEntries: [initialPath] }
  );
  return render(<RouterProvider router={router} />);
}

describe('ProtectedRoute', () => {
  beforeEach(() => {
    useAuthStore.setState({ user: null, accessToken: null });
  });

  it('redirects to /login when there is no access token', () => {
    renderWithRouter('/secret');
    expect(screen.getByText('Trang đăng nhập')).toBeInTheDocument();
  });

  it('renders the protected content when authenticated', () => {
    useAuthStore.setState({ user: { id: '1', full_name: 'A', role: 'HR' }, accessToken: 'tok' });
    renderWithRouter('/secret');
    expect(screen.getByText('Nội dung bảo mật')).toBeInTheDocument();
  });
});
```

- [ ] **Step 19: Run test to verify it passes**

Run: `cd frontend && npm run test -- ProtectedRoute`
Expected: 2 passed

- [ ] **Step 20: Create `frontend/src/router.jsx`**

```jsx
import { createBrowserRouter } from 'react-router-dom';
import Login from './pages/Login';

export const router = createBrowserRouter([
  { path: '/login', element: <Login /> },
]);
```

- [ ] **Step 21: Replace `frontend/src/App.jsx`**

```jsx
import { RouterProvider } from 'react-router-dom';
import { router } from './router';

function App() {
  return <RouterProvider router={router} />;
}

export default App;
```

- [ ] **Step 22: Update `frontend/src/App.test.jsx`** (App now renders the router, not a static placeholder — the assertion still holds because `/login` — the only registered route, and the default in `MemoryRouter`-less `createBrowserRouter` under jsdom's default `/` URL falls through to no match; route to `/login` explicitly via history)

```jsx
import { render, screen } from '@testing-library/react';
import { describe, it, expect, beforeEach } from 'vitest';
import App from './App';

describe('App', () => {
  beforeEach(() => {
    window.history.pushState({}, '', '/login');
  });

  it('renders the FUWA brand mark on the login route', () => {
    render(<App />);
    expect(screen.getByText('FUWA AMS')).toBeInTheDocument();
  });
});
```

- [ ] **Step 23: Run full frontend suite to verify no regressions**

Run: `cd frontend && npm run test`
Expected: all passing

- [ ] **Step 24: Commit the frontend change**

```bash
git add frontend/src/store frontend/src/api frontend/src/pages/Login.jsx frontend/src/pages/Login.test.jsx frontend/src/components/ProtectedRoute.jsx frontend/src/components/ProtectedRoute.test.jsx frontend/src/router.jsx frontend/src/App.jsx frontend/src/App.test.jsx
git commit -m "feat: add auth (login, session store, protected routes)"
```

---

# Task 3: Form primitives — Button, Input, Select, Checkbox, DayChip

Ported from `docs/FUWA Design System/components/forms/{Button,FormControls}.jsx` (`React.createElement` + inline style → JSX + Tailwind). Two deliberate accessibility improvements over the reference: `Input`/`Select` use a real `<label htmlFor>`/`<input id>` pairing via `useId()` (the reference used an unassociated styled `<div>` as a label — not screen-reader- or `getByLabelText`-accessible); `DayChip` is a `<button type="button">` instead of a clickable `<div>` (keyboard-focusable).

**Files:**
- Create: `frontend/src/components/forms/{Button,Input,Select,Checkbox,DayChip}.jsx`
- Test: `frontend/src/components/forms/{Button,Input,Select,Checkbox,DayChip}.test.jsx`

**Interfaces:**
- Produces: `<Button variant="primary|secondary|warning|danger|ghost" size="md|lg" disabled icon onClick type>`, `<Input label placeholder value onChange type required>`, `<Select label value onChange options={[{value,label}]}>`, `<Checkbox label checked onChange>`, `<DayChip label active onClick>`. Every later page task imports these.

- [ ] **Step 1: Write the failing tests**

`frontend/src/components/forms/Button.test.jsx`:
```jsx
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import Button from './Button';

describe('Button', () => {
  it('renders children and handles click', () => {
    const onClick = vi.fn();
    render(<Button onClick={onClick}>Lưu</Button>);
    fireEvent.click(screen.getByRole('button', { name: 'Lưu' }));
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it('does not fire onClick when disabled', () => {
    const onClick = vi.fn();
    render(<Button onClick={onClick} disabled>Lưu</Button>);
    fireEvent.click(screen.getByRole('button', { name: 'Lưu' }));
    expect(onClick).not.toHaveBeenCalled();
  });
});
```

`frontend/src/components/forms/Input.test.jsx`:
```jsx
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import Input from './Input';

describe('Input', () => {
  it('associates the label and reports changes', () => {
    const onChange = vi.fn();
    render(<Input label="Họ tên" value="" onChange={onChange} />);
    fireEvent.change(screen.getByLabelText('Họ tên'), { target: { value: 'Nguyen Van A' } });
    expect(onChange).toHaveBeenCalledTimes(1);
  });
});
```

`frontend/src/components/forms/Select.test.jsx`:
```jsx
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
```

`frontend/src/components/forms/Checkbox.test.jsx`:
```jsx
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import Checkbox from './Checkbox';

describe('Checkbox', () => {
  it('toggles via label click', () => {
    const onChange = vi.fn();
    render(<Checkbox label="Ca mặc định" checked={false} onChange={onChange} />);
    fireEvent.click(screen.getByLabelText('Ca mặc định'));
    expect(onChange).toHaveBeenCalledTimes(1);
  });
});
```

`frontend/src/components/forms/DayChip.test.jsx`:
```jsx
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import DayChip from './DayChip';

describe('DayChip', () => {
  it('calls onClick and reflects active state via styling class', () => {
    const onClick = vi.fn();
    render(<DayChip label="T2" active onClick={onClick} />);
    const chip = screen.getByRole('button', { name: 'T2' });
    fireEvent.click(chip);
    expect(onClick).toHaveBeenCalledTimes(1);
    expect(chip.className).toContain('bg-primary-tint-strong');
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm run test -- components/forms`
Expected: FAIL — none of the 5 component files exist yet

- [ ] **Step 3: Create `frontend/src/components/forms/Button.jsx`**

```jsx
const VARIANT_CLASSES = {
  primary: 'bg-primary hover:bg-primary-hover text-white border-transparent shadow-sm',
  secondary: 'bg-white hover:bg-surface-sunken text-ink-800 border-line',
  warning: 'bg-warning hover:bg-secondary-hover text-ink-900 border-transparent',
  danger: 'bg-danger hover:bg-danger-hover text-white border-transparent',
  ghost: 'bg-transparent hover:bg-primary-tint text-primary border-transparent',
};

const SIZE_CLASSES = {
  md: 'px-[18px] py-[10px] text-[13.5px]',
  lg: 'px-[22px] py-[13px] text-[13.5px]',
};

function Button({ variant = 'primary', size = 'md', disabled, icon, children, onClick, type = 'button' }) {
  const variantClass = disabled
    ? 'bg-surface-sunken text-ink-400 border-transparent cursor-not-allowed'
    : VARIANT_CLASSES[variant] || VARIANT_CLASSES.primary;
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={`inline-flex items-center justify-center gap-2 rounded-lg border font-body font-semibold transition-colors duration-150 ${variantClass} ${SIZE_CLASSES[size] || SIZE_CLASSES.md}`}
    >
      {icon}
      {children}
    </button>
  );
}

export default Button;
```

- [ ] **Step 4: Create `frontend/src/components/forms/Input.jsx`**

```jsx
import { useId } from 'react';

function Input({ label, placeholder, value, onChange, type = 'text', required }) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1.5 font-body">
      {label && (
        <label htmlFor={id} className="text-[12.5px] font-semibold text-ink-400">
          {label}
        </label>
      )}
      <input
        id={id}
        type={type}
        placeholder={placeholder}
        value={value}
        onChange={onChange}
        required={required}
        className="px-[12px] py-[10px] rounded-lg border border-line text-[13.5px] font-body outline-none transition-shadow duration-150 focus:border-primary focus:shadow-focus"
      />
    </div>
  );
}

export default Input;
```

- [ ] **Step 5: Create `frontend/src/components/forms/Select.jsx`**

```jsx
import { useId } from 'react';

function Select({ label, value, onChange, options = [] }) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1.5 font-body">
      {label && (
        <label htmlFor={id} className="text-[12.5px] font-semibold text-ink-400">
          {label}
        </label>
      )}
      <select
        id={id}
        value={value}
        onChange={onChange}
        className="px-[12px] py-[10px] rounded-lg border border-line text-[13.5px] font-body bg-white outline-none focus:border-primary focus:shadow-focus"
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  );
}

export default Select;
```

- [ ] **Step 6: Create `frontend/src/components/forms/Checkbox.jsx`**

```jsx
function Checkbox({ label, checked, onChange }) {
  return (
    <label className="flex items-center gap-2 font-body text-[13px] text-ink-800 cursor-pointer">
      <input type="checkbox" checked={checked} onChange={onChange} className="w-4 h-4 accent-primary" />
      {label}
    </label>
  );
}

export default Checkbox;
```

- [ ] **Step 7: Create `frontend/src/components/forms/DayChip.jsx`**

```jsx
function DayChip({ label, active, onClick }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`w-[42px] h-[34px] rounded-lg flex items-center justify-center text-[12.5px] font-semibold font-body border transition-colors duration-150 ${
        active ? 'bg-primary-tint-strong text-primary border-primary' : 'bg-white text-ink-600 border-line'
      }`}
    >
      {label}
    </button>
  );
}

export default DayChip;
```

- [ ] **Step 8: Run tests to verify they pass**

Run: `cd frontend && npm run test -- components/forms`
Expected: 6 passed

- [ ] **Step 9: Commit**

```bash
git add frontend/src/components/forms
git commit -m "feat: port form primitives (Button, Input, Select, Checkbox, DayChip) to Tailwind"
```

---

# Task 4: Feedback primitives — Badge, ProgressBar, Toast

Ported from `docs/FUWA Design System/components/feedback/Feedback.jsx`.

**Files:**
- Create: `frontend/src/components/feedback/{Badge,ProgressBar,Toast}.jsx`
- Test: `frontend/src/components/feedback/{Badge,ProgressBar,Toast}.test.jsx`

**Interfaces:**
- Produces: `<Badge tone="success|warning|danger|neutral|info">`, `<ProgressBar value={0-100} tone="success|warning|danger">`, `<Toast message visible>`.

- [ ] **Step 1: Write the failing tests**

`frontend/src/components/feedback/Badge.test.jsx`:
```jsx
import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import Badge from './Badge';

describe('Badge', () => {
  it('renders children with the tone class', () => {
    render(<Badge tone="danger">Vắng</Badge>);
    expect(screen.getByText('Vắng').className).toContain('bg-danger-tint');
  });
});
```

`frontend/src/components/feedback/ProgressBar.test.jsx`:
```jsx
import { render } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import ProgressBar from './ProgressBar';

describe('ProgressBar', () => {
  it('sets the fill width from value', () => {
    const { container } = render(<ProgressBar value={42} />);
    const fill = container.querySelector('div > div');
    expect(fill.style.width).toBe('42%');
  });
});
```

`frontend/src/components/feedback/Toast.test.jsx`:
```jsx
import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import Toast from './Toast';

describe('Toast', () => {
  it('shows the message and toggles visibility class', () => {
    const { rerender } = render(<Toast message="Đã lưu" visible={false} />);
    expect(screen.getByText('Đã lưu').className).toContain('opacity-0');
    rerender(<Toast message="Đã lưu" visible />);
    expect(screen.getByText('Đã lưu').className).toContain('opacity-100');
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm run test -- components/feedback`
Expected: FAIL — none of the 3 component files exist yet

- [ ] **Step 3: Create `frontend/src/components/feedback/Badge.jsx`**

```jsx
const TONES = {
  success: 'bg-success-tint text-[#1B7A34]',
  warning: 'bg-warning-tint text-[#8A6D1A]',
  danger: 'bg-danger-tint text-danger',
  neutral: 'bg-surface-sunken text-ink-600',
  info: 'bg-info-tint text-info',
};

function Badge({ tone = 'neutral', children }) {
  return (
    <span className={`inline-block px-[10px] py-[3px] rounded-pill text-xs font-semibold font-body ${TONES[tone] || TONES.neutral}`}>
      {children}
    </span>
  );
}

export default Badge;
```

- [ ] **Step 4: Create `frontend/src/components/feedback/ProgressBar.jsx`**

```jsx
const TONE_COLORS = {
  success: 'bg-primary',
  warning: 'bg-warning',
  danger: 'bg-danger',
};

function ProgressBar({ value = 0, tone = 'success' }) {
  return (
    <div className="h-[7px] bg-surface-sunken rounded-pill overflow-hidden">
      <div
        className={`h-full rounded-pill transition-[width] duration-250 ${TONE_COLORS[tone] || TONE_COLORS.success}`}
        style={{ width: `${value}%` }}
      />
    </div>
  );
}

export default ProgressBar;
```

- [ ] **Step 5: Create `frontend/src/components/feedback/Toast.jsx`**

```jsx
function Toast({ message, visible }) {
  return (
    <div
      className={`fixed bottom-6 left-1/2 -translate-x-1/2 bg-ink-900 text-white px-5 py-3 rounded-lg text-[13.5px] font-body shadow-lg transition-all duration-250 pointer-events-none ${
        visible ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-3'
      }`}
    >
      {message}
    </div>
  );
}

export default Toast;
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `cd frontend && npm run test -- components/feedback`
Expected: 3 passed

- [ ] **Step 7: Commit**

```bash
git add frontend/src/components/feedback
git commit -m "feat: port feedback primitives (Badge, ProgressBar, Toast) to Tailwind"
```

---

# Task 5: Data-display primitives — Card, KpiCard, Table, DeviceStatusDot

Ported from `docs/FUWA Design System/components/data-display/DataDisplay.jsx`, with two deliberate interface extensions later page tasks need: `Table` gains a per-column `render(row)` function (the reference only did `row[c.key]`, insufficient once cells need a `Badge`/button/formatted value) and a `rowKey` prop (falls back to array index); `KpiCard` takes a `colorClassName` Tailwind class instead of a raw CSS-variable string (the reference passed `color="var(--color-primary)"` — meaningless once there's no CSS-variable stylesheet backing it).

**Files:**
- Create: `frontend/src/components/data-display/{Card,KpiCard,Table,DeviceStatusDot}.jsx`
- Test: `frontend/src/components/data-display/{Card,KpiCard,Table,DeviceStatusDot}.test.jsx`

**Interfaces:**
- Produces: `<Card className>`, `<KpiCard label value sub colorClassName>`, `<Table columns={[{key,label,width,render}]} rows rowKey>`, `<DeviceStatusDot online label>`.

- [ ] **Step 1: Write the failing tests**

`frontend/src/components/data-display/Card.test.jsx`:
```jsx
import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import Card from './Card';

describe('Card', () => {
  it('renders children inside a surfaced container', () => {
    render(<Card>Nội dung</Card>);
    expect(screen.getByText('Nội dung')).toBeInTheDocument();
  });
});
```

`frontend/src/components/data-display/KpiCard.test.jsx`:
```jsx
import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import KpiCard from './KpiCard';

describe('KpiCard', () => {
  it('renders label, value and sub text', () => {
    render(<KpiCard label="Tổng nhân viên" value="42" sub="+2 tuần này" />);
    expect(screen.getByText('Tổng nhân viên')).toBeInTheDocument();
    expect(screen.getByText('42')).toBeInTheDocument();
    expect(screen.getByText('+2 tuần này')).toBeInTheDocument();
  });
});
```

`frontend/src/components/data-display/Table.test.jsx`:
```jsx
import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import Table from './Table';

const columns = [
  { key: 'name', label: 'Họ tên' },
  { key: 'status', label: 'Trạng thái', render: (row) => `[${row.status}]` },
];
const rows = [{ id: '1', name: 'Nguyen Van A', status: 'on_time' }];

describe('Table', () => {
  it('renders header labels and row cells, using render() when provided', () => {
    render(<Table columns={columns} rows={rows} rowKey="id" />);
    expect(screen.getByText('Họ tên')).toBeInTheDocument();
    expect(screen.getByText('Nguyen Van A')).toBeInTheDocument();
    expect(screen.getByText('[on_time]')).toBeInTheDocument();
  });
});
```

`frontend/src/components/data-display/DeviceStatusDot.test.jsx`:
```jsx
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm run test -- components/data-display`
Expected: FAIL — none of the 4 component files exist yet

- [ ] **Step 3: Create `frontend/src/components/data-display/Card.jsx`**

```jsx
function Card({ children, className = '' }) {
  return <div className={`bg-surface border border-line rounded-xl p-5 shadow-sm font-body ${className}`}>{children}</div>;
}

export default Card;
```

- [ ] **Step 4: Create `frontend/src/components/data-display/KpiCard.jsx`**

```jsx
import Card from './Card';

function KpiCard({ label, value, sub, colorClassName = 'text-ink-800' }) {
  return (
    <Card>
      <div className="text-[12.5px] font-semibold text-ink-400">{label}</div>
      <div className={`text-[28px] font-extrabold font-display mt-2 ${colorClassName}`}>{value}</div>
      {sub && <div className="text-xs text-ink-400 mt-1">{sub}</div>}
    </Card>
  );
}

export default KpiCard;
```

- [ ] **Step 5: Create `frontend/src/components/data-display/Table.jsx`**

```jsx
function Table({ columns, rows, rowKey }) {
  const gridTemplateColumns = columns.map((c) => c.width || '1fr').join(' ');
  return (
    <div className="bg-white border border-line rounded-xl overflow-hidden font-body">
      <div className="grid px-5 py-3 text-xs font-bold text-ink-400 tracking-wide border-b border-surface-sunken" style={{ gridTemplateColumns }}>
        {columns.map((c) => (
          <div key={c.key}>{c.label}</div>
        ))}
      </div>
      {rows.map((row, i) => (
        <div
          key={rowKey ? row[rowKey] : i}
          className={`grid px-5 py-3 text-[13.5px] items-center hover:bg-surface-app transition-colors duration-150 ${
            i < rows.length - 1 ? 'border-b border-surface-sunken' : ''
          }`}
          style={{ gridTemplateColumns }}
        >
          {columns.map((c) => (
            <div key={c.key}>{c.render ? c.render(row) : row[c.key]}</div>
          ))}
        </div>
      ))}
    </div>
  );
}

export default Table;
```

- [ ] **Step 6: Create `frontend/src/components/data-display/DeviceStatusDot.jsx`**

```jsx
function DeviceStatusDot({ online, label }) {
  return (
    <div className={`inline-flex items-center gap-1.5 text-[13px] font-semibold font-body ${online ? 'text-success' : 'text-danger'}`}>
      <span className={`w-[7px] h-[7px] rounded-full ${online ? 'bg-success' : 'bg-danger'}`} />
      {label || (online ? 'Online' : 'Offline')}
    </div>
  );
}

export default DeviceStatusDot;
```

- [ ] **Step 7: Run tests to verify they pass**

Run: `cd frontend && npm run test -- components/data-display`
Expected: 5 passed

- [ ] **Step 8: Commit**

```bash
git add frontend/src/components/data-display
git commit -m "feat: port data-display primitives (Card, KpiCard, Table, DeviceStatusDot) to Tailwind"
```

---

# Task 6: Navigation (SidebarNav, PillTabs) + Modal + AppShell layout

Ported from `docs/FUWA Design System/components/{navigation/Navigation,overlays/Modal}.jsx`. `SidebarNav`'s `items[].icon` changes from the reference's `data-lucide="name"` string attribute (only works with the CDN `lucide.js` DOM-scanning script, not a real bundler) to an actual `lucide-react` icon **component** passed by the caller — this task's `AppShell` is the only caller and supplies real icon components.

**Files:**
- Create: `frontend/src/components/navigation/{SidebarNav,PillTabs}.jsx`
- Create: `frontend/src/components/overlays/Modal.jsx`
- Create: `frontend/src/components/layout/AppShell.jsx`
- Modify: `frontend/src/router.jsx` (wrap an empty protected route tree in `AppShell`)
- Test: `frontend/src/components/navigation/{SidebarNav,PillTabs}.test.jsx`, `frontend/src/components/overlays/Modal.test.jsx`, `frontend/src/components/layout/AppShell.test.jsx`

**Interfaces:**
- Produces: `<SidebarNav items={[{id,label,icon:Component}]} activeId onSelect companyName userLine>`, `<PillTabs tabs={[{id,label}]} activeId onSelect>`, `<Modal open title onClose footer>`, `<AppShell>` (layout route component — no props, reads `useAuthStore`/`useLocation`/`useNavigate` itself).
- Consumes: `useAuthStore` (Task 2), `logout()` from `api/auth.js` (Task 2).
- Note for Task 7 onward: each page task appends its own route object to `router.jsx`'s `AppShell` `children` array — this task leaves that array empty (no page exists yet).

- [ ] **Step 1: Write the failing tests**

`frontend/src/components/navigation/SidebarNav.test.jsx`:
```jsx
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { LayoutDashboard } from 'lucide-react';
import SidebarNav from './SidebarNav';

describe('SidebarNav', () => {
  it('renders items and calls onSelect with the clicked id', () => {
    const onSelect = vi.fn();
    render(
      <SidebarNav
        items={[{ id: '/dashboard', label: 'Tổng quan', icon: LayoutDashboard }]}
        activeId="/dashboard"
        onSelect={onSelect}
        userLine="Nguyen Van A · HR"
      />
    );
    expect(screen.getByText('Nguyen Van A · HR')).toBeInTheDocument();
    fireEvent.click(screen.getByText('Tổng quan'));
    expect(onSelect).toHaveBeenCalledWith('/dashboard');
  });
});
```

`frontend/src/components/navigation/PillTabs.test.jsx`:
```jsx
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
```

`frontend/src/components/overlays/Modal.test.jsx`:
```jsx
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import Modal from './Modal';

describe('Modal', () => {
  it('renders nothing when closed', () => {
    render(<Modal open={false} title="X" onClose={() => {}}>Body</Modal>);
    expect(screen.queryByText('Body')).not.toBeInTheDocument();
  });

  it('renders title, children, footer when open and closes on backdrop click', () => {
    const onClose = vi.fn();
    render(
      <Modal open title="Chi tiết" onClose={onClose} footer={<button>Đóng</button>}>
        Nội dung modal
      </Modal>
    );
    expect(screen.getByText('Chi tiết')).toBeInTheDocument();
    expect(screen.getByText('Nội dung modal')).toBeInTheDocument();
    fireEvent.click(screen.getByText('Nội dung modal').closest('div').parentElement);
    expect(onClose).toHaveBeenCalled();
  });
});
```

`frontend/src/components/layout/AppShell.test.jsx`:
```jsx
import { render, screen } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router-dom';
import { describe, it, expect, beforeEach } from 'vitest';
import AppShell from './AppShell';
import { useAuthStore } from '../../store/authStore';

function renderShell() {
  const router = createMemoryRouter(
    [{ element: <AppShell />, children: [{ path: '/dashboard', element: <div>Nội dung trang</div> }] }],
    { initialEntries: ['/dashboard'] }
  );
  return render(<RouterProvider router={router} />);
}

describe('AppShell', () => {
  beforeEach(() => {
    useAuthStore.setState({ user: { id: '1', full_name: 'Nguyen Van A', role: 'HR' }, accessToken: 'tok' });
  });

  it('renders the sidebar nav and the active page content', () => {
    renderShell();
    expect(screen.getByText('Tổng quan')).toBeInTheDocument();
    expect(screen.getByText('Nội dung trang')).toBeInTheDocument();
    expect(screen.getByText(/Nguyen Van A/)).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm run test -- SidebarNav PillTabs Modal AppShell`
Expected: FAIL — none of the 4 component files exist yet

- [ ] **Step 3: Create `frontend/src/components/navigation/SidebarNav.jsx`**

```jsx
function SidebarNav({ items, activeId, onSelect, companyName = 'FUWA', userLine = '' }) {
  return (
    <div className="w-sidebar shrink-0 bg-white border-r border-line flex flex-col h-full font-body">
      <div className="px-[18px] py-5 flex items-center gap-2.5 border-b border-surface-sunken">
        <div className="w-[38px] h-[38px] rounded-lg bg-primary text-white flex items-center justify-center font-extrabold text-base font-display shrink-0">
          F
        </div>
        <div className="min-w-0">
          <div className="font-bold text-sm truncate">{companyName}</div>
          {userLine && <div className="text-xs text-ink-400 truncate">{userLine}</div>}
        </div>
      </div>
      <div className="flex-1 px-3 py-3.5 flex flex-col gap-0.5 overflow-y-auto">
        {items.map((item) => {
          const active = item.id === activeId;
          const Icon = item.icon;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onSelect && onSelect(item.id)}
              className={`flex items-center gap-2.5 px-3 py-[9px] rounded-md text-[13.5px] transition-colors duration-150 text-left ${
                active ? 'font-bold text-primary bg-primary-tint-strong' : 'font-medium text-ink-600 hover:bg-surface-app'
              }`}
            >
              {Icon && <Icon size={17} className="shrink-0" />}
              <span>{item.label}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}

export default SidebarNav;
```

- [ ] **Step 4: Create `frontend/src/components/navigation/PillTabs.jsx`**

```jsx
function PillTabs({ tabs, activeId, onSelect }) {
  return (
    <div className="inline-flex flex-wrap bg-surface-sunken rounded-lg p-1 gap-0.5 font-body">
      {tabs.map((t) => {
        const active = t.id === activeId;
        return (
          <button
            key={t.id}
            type="button"
            onClick={() => onSelect && onSelect(t.id)}
            className={`px-4 py-2 rounded-md text-[13px] font-semibold transition-all duration-150 ${
              active ? 'bg-white text-primary shadow-xs' : 'bg-transparent text-ink-600'
            }`}
          >
            {t.label}
          </button>
        );
      })}
    </div>
  );
}

export default PillTabs;
```

- [ ] **Step 5: Create `frontend/src/components/overlays/Modal.jsx`**

```jsx
function Modal({ open, title, children, onClose, footer }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 bg-[rgba(26,34,38,0.35)] flex items-center justify-center z-50" onClick={onClose}>
      <div className="bg-white rounded-2xl p-6 min-w-[420px] shadow-lg font-body" onClick={(e) => e.stopPropagation()}>
        {title && <div className="text-[15.5px] font-bold font-display mb-4">{title}</div>}
        {children}
        {footer && <div className="flex justify-end gap-2.5 mt-5">{footer}</div>}
      </div>
    </div>
  );
}

export default Modal;
```

- [ ] **Step 6: Create `frontend/src/components/layout/AppShell.jsx`**

```jsx
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import { LayoutDashboard, CalendarDays, ClipboardList, Users, Building2, Cpu, LogOut } from 'lucide-react';
import SidebarNav from '../navigation/SidebarNav';
import { useAuthStore } from '../../store/authStore';
import { logout as logoutApi } from '../../api/auth';

const NAV_ITEMS = [
  { id: '/dashboard', label: 'Tổng quan', icon: LayoutDashboard },
  { id: '/calendar', label: 'Lịch chấm công', icon: CalendarDays },
  { id: '/attendance', label: 'Chấm công', icon: ClipboardList },
  { id: '/employees', label: 'Nhân viên', icon: Users },
  { id: '/organization', label: 'Ca, PB & Cơ sở', icon: Building2 },
  { id: '/devices', label: 'Thiết bị', icon: Cpu },
];

function AppShell() {
  const location = useLocation();
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const logoutStore = useAuthStore((s) => s.logout);

  async function handleLogout() {
    try {
      await logoutApi();
    } finally {
      logoutStore();
      navigate('/login');
    }
  }

  return (
    <div className="flex h-screen bg-surface-app">
      <SidebarNav
        items={NAV_ITEMS}
        activeId={location.pathname}
        onSelect={(id) => navigate(id)}
        userLine={user ? `${user.full_name} · ${user.role}` : ''}
      />
      <div className="flex-1 flex flex-col overflow-hidden">
        <div className="flex justify-end px-8 py-4 border-b border-line bg-white">
          <button type="button" onClick={handleLogout} className="flex items-center gap-1.5 text-[13px] font-semibold text-ink-600 hover:text-danger">
            <LogOut size={16} />
            Đăng xuất
          </button>
        </div>
        <div className="flex-1 overflow-y-auto px-8 py-7 max-w-content">
          <Outlet />
        </div>
      </div>
    </div>
  );
}

export default AppShell;
```

- [ ] **Step 7: Run tests to verify they pass**

Run: `cd frontend && npm run test -- SidebarNav PillTabs Modal AppShell`
Expected: 5 passed

- [ ] **Step 8: Wire `AppShell` into `frontend/src/router.jsx`**

```jsx
import { createBrowserRouter } from 'react-router-dom';
import Login from './pages/Login';
import ProtectedRoute from './components/ProtectedRoute';
import AppShell from './components/layout/AppShell';

export const router = createBrowserRouter([
  { path: '/login', element: <Login /> },
  {
    element: <ProtectedRoute />,
    children: [{ element: <AppShell />, children: [] }],
  },
]);
```

- [ ] **Step 9: Run full frontend suite to verify no regressions**

Run: `cd frontend && npm run test`
Expected: all passing

- [ ] **Step 10: Commit**

```bash
git add frontend/src/components/navigation frontend/src/components/overlays frontend/src/components/layout frontend/src/router.jsx
git commit -m "feat: port navigation/overlay primitives, add AppShell layout"
```

---

# Task 7: Dashboard page

Consumes `GET /api/dashboard/summary` — response shape from `backend/app/schemas/dashboard.py`'s `DashboardSummaryOut`: `{date, stats:{total_employees,on_time,late,remote,absent}, recent_checkins:[{employee_id,full_name,department,check_in_time,status,type}], shifts_today:[{name,start,end,count}], by_department:[{department,count}]}`.

**Files:**
- Create: `frontend/src/api/dashboard.js`
- Create: `frontend/src/hooks/useDashboardSummary.js`
- Create: `frontend/src/pages/Dashboard.jsx`
- Modify: `frontend/src/router.jsx` (add `/` redirect and `/dashboard` route)
- Test: `frontend/src/pages/Dashboard.test.jsx`

**Interfaces:**
- Produces: `getDashboardSummary() -> {date, stats, recent_checkins, shifts_today, by_department}` from `api/dashboard.js`.
- Produces: `useDashboardSummary() -> {data, loading, error, refetch}` — the hook pattern every later data-fetching task follows verbatim (only the API call and returned shape differ).

- [ ] **Step 1: Write the failing test — create `frontend/src/pages/Dashboard.test.jsx`**

```jsx
import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Dashboard from './Dashboard';

vi.mock('../api/dashboard', () => ({
  getDashboardSummary: vi.fn(),
}));

import { getDashboardSummary } from '../api/dashboard';

const SAMPLE = {
  date: '2026-07-22',
  stats: { total_employees: 42, on_time: 31, late: 9, remote: 3, absent: 2 },
  recent_checkins: [
    { employee_id: 'e1', full_name: 'Nguyen Van A', department: 'IT', check_in_time: '2026-07-22T08:20:00+07:00', status: 'on_time', type: 'onsite' },
  ],
  shifts_today: [{ name: 'Ca hành chính', start: '08:30', end: '17:30', count: 40 }],
  by_department: [{ department: 'IT', count: 10 }],
};

describe('Dashboard', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders KPI stats and today's check-ins after loading", async () => {
    getDashboardSummary.mockResolvedValue(SAMPLE);
    render(<Dashboard />);
    expect(await screen.findByText('42')).toBeInTheDocument();
    expect(screen.getByText('Nguyen Van A')).toBeInTheDocument();
    expect(screen.getByText('Đúng giờ')).toBeInTheDocument();
  });

  it('shows the error message when the request fails', async () => {
    getDashboardSummary.mockRejectedValue({ response: { data: { error: { message: 'Lỗi tải dashboard' } } } });
    render(<Dashboard />);
    expect(await screen.findByText('Lỗi tải dashboard')).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm run test -- Dashboard`
Expected: FAIL — `Cannot find module './Dashboard'`

- [ ] **Step 3: Create `frontend/src/api/dashboard.js`**

```js
import { api } from './client';

export async function getDashboardSummary() {
  const { data } = await api.get('/api/dashboard/summary');
  return data.data;
}
```

- [ ] **Step 4: Create `frontend/src/hooks/useDashboardSummary.js`**

```js
import { useEffect, useState, useCallback } from 'react';
import { getDashboardSummary } from '../api/dashboard';

export function useDashboardSummary() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getDashboardSummary()
      .then(setData)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được dữ liệu'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { data, loading, error, refetch };
}
```

- [ ] **Step 5: Create `frontend/src/pages/Dashboard.jsx`**

```jsx
import KpiCard from '../components/data-display/KpiCard';
import Badge from '../components/feedback/Badge';
import { useDashboardSummary } from '../hooks/useDashboardSummary';

const STATUS_BADGE = {
  on_time: { tone: 'success', label: 'Đúng giờ' },
  late: { tone: 'warning', label: 'Muộn' },
  incomplete: { tone: 'neutral', label: 'Chưa hoàn tất' },
  absent: { tone: 'danger', label: 'Vắng' },
  manual: { tone: 'info', label: 'Chấm tay' },
};

function initials(fullName) {
  return fullName.split(' ').slice(-2).map((w) => w[0]).join('').toUpperCase();
}

function Dashboard() {
  const { data, loading, error } = useDashboardSummary();

  if (loading) return <div className="text-sm text-ink-400">Đang tải...</div>;
  if (error) return <div className="text-sm text-danger">{error}</div>;

  return (
    <div>
      <div className="mb-6">
        <div className="text-[22px] font-extrabold font-display">Tổng quan</div>
        <div className="text-[13px] text-ink-400 mt-0.5">{data.date}</div>
      </div>

      <div className="grid grid-cols-4 gap-4 mb-6">
        <KpiCard label="Tổng nhân viên" value={data.stats.total_employees} colorClassName="text-primary" />
        <KpiCard label="Đúng giờ hôm nay" value={data.stats.on_time} colorClassName="text-success" />
        <KpiCard label="Đi muộn hôm nay" value={data.stats.late} colorClassName="text-secondary" />
        <KpiCard label="Làm remote hôm nay" value={data.stats.remote} colorClassName="text-ink-600" />
      </div>

      <div className="grid grid-cols-[1.4fr_1fr] gap-4 mb-4 items-start">
        <div className="bg-white border border-line rounded-xl p-5 shadow-sm">
          <div className="text-[15.5px] font-bold font-display mb-3.5">Chấm công hôm nay</div>
          {data.recent_checkins.length === 0 && <div className="text-[13px] text-ink-400">Chưa có ai chấm công hôm nay</div>}
          {data.recent_checkins.map((r, i) => {
            const meta = STATUS_BADGE[r.status] || STATUS_BADGE.incomplete;
            return (
              <div
                key={r.employee_id + i}
                className={`flex items-center gap-3 py-2.5 ${i < data.recent_checkins.length - 1 ? 'border-b border-surface-sunken' : ''}`}
              >
                <div className="w-8 h-8 rounded-full bg-primary-tint-strong text-primary font-bold text-[12.5px] flex items-center justify-center shrink-0">
                  {initials(r.full_name)}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="font-semibold text-[13.5px] truncate">{r.full_name}</div>
                  <div className="text-xs text-ink-400 truncate">{r.department || '—'}</div>
                </div>
                <div className="text-[13px] text-ink-600 w-14 text-right">{r.check_in_time.slice(11, 16)}</div>
                <Badge tone={meta.tone}>{meta.label}</Badge>
              </div>
            );
          })}
        </div>

        <div className="bg-white border border-line rounded-xl p-5 shadow-sm">
          <div className="text-[15.5px] font-bold font-display mb-3.5">Nhân sự theo phòng ban</div>
          {data.by_department.map((d) => {
            const pct = data.stats.total_employees > 0 ? Math.round((d.count / data.stats.total_employees) * 100) : 0;
            return (
              <div key={d.department} className="mb-3.5">
                <div className="flex justify-between text-[13px] mb-1.5">
                  <span className="font-semibold">{d.department}</span>
                  <span className="text-ink-400">{d.count} người</span>
                </div>
                <div className="h-[7px] bg-surface-sunken rounded-pill overflow-hidden">
                  <div className="h-full bg-primary rounded-pill" style={{ width: `${pct}%` }} />
                </div>
              </div>
            );
          })}
        </div>
      </div>

      <div className="bg-white border border-line rounded-xl p-5 shadow-sm">
        <div className="text-[15.5px] font-bold font-display mb-3.5">Ca làm đang áp dụng</div>
        <div className="grid grid-cols-4 gap-3.5">
          {data.shifts_today.map((s) => (
            <div key={s.name} className="border border-surface-sunken rounded-lg p-3.5">
              <div className="font-bold text-sm">{s.name}</div>
              <div className="text-[12.5px] text-ink-400 mt-1">{s.start} - {s.end}</div>
              <div className="text-[12.5px] text-primary font-semibold mt-2">{s.count} nhân viên</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export default Dashboard;
```

- [ ] **Step 6: Run test to verify it passes**

Run: `cd frontend && npm run test -- Dashboard`
Expected: 2 passed

- [ ] **Step 7: Add the route — modify `frontend/src/router.jsx`**

```jsx
import { createBrowserRouter, Navigate } from 'react-router-dom';
import Login from './pages/Login';
import Dashboard from './pages/Dashboard';
import ProtectedRoute from './components/ProtectedRoute';
import AppShell from './components/layout/AppShell';

export const router = createBrowserRouter([
  { path: '/login', element: <Login /> },
  {
    element: <ProtectedRoute />,
    children: [
      {
        element: <AppShell />,
        children: [
          { path: '/', element: <Navigate to="/dashboard" replace /> },
          { path: '/dashboard', element: <Dashboard /> },
        ],
      },
    ],
  },
]);
```

- [ ] **Step 8: Run full frontend suite to verify no regressions**

Run: `cd frontend && npm run test`
Expected: all passing

- [ ] **Step 9: Commit**

```bash
git add frontend/src/api/dashboard.js frontend/src/hooks/useDashboardSummary.js frontend/src/pages/Dashboard.jsx frontend/src/pages/Dashboard.test.jsx frontend/src/router.jsx
git commit -m "feat: add Dashboard page"
```

---

# Task 8: Organization page — Shifts / Departments / Offices

Three CRUD panels behind one `PillTabs` switcher, matching `docs/design_handoff_cham_cong/Admin_Web.dc.html` lines 548-750 ("Ca làm, Phòng ban & Cơ sở"). Field names from `backend/app/schemas/{shift,department,office}.py`. Split into 3 panel files (each ~90 lines) rather than one large page file, per this plan's file-structure principle of one clear responsibility per file.

**Files:**
- Create: `frontend/src/api/{shifts,departments,offices}.js`
- Create: `frontend/src/hooks/{useShifts,useDepartments,useOffices}.js`
- Create: `frontend/src/pages/organization/{ShiftsPanel,DepartmentsPanel,OfficesPanel}.jsx`
- Create: `frontend/src/pages/Organization.jsx`
- Modify: `frontend/src/router.jsx` (add `/organization`)
- Test: `frontend/src/hooks/useShifts.test.js`, `frontend/src/pages/organization/ShiftsPanel.test.jsx`

**Interfaces:**
- Produces: `getShifts/createShift/updateShift`, `getDepartments/createDepartment/updateDepartment`, `getOffices/createOffice/updateOffice` (all `api/*.js`).
- Produces: `useShifts() -> {shifts, loading, error, refetch}`, `useDepartments() -> {departments, ...}`, `useOffices() -> {offices, ...}` — **consumed by Task 9 (Employees), Task 10 (Calendar), Task 11 (Attendance Daily)** for filter dropdowns and forms.
- `ShiftOut`/`DepartmentOut`/`OfficeOut` fields (from backend schemas, verbatim): Shift `{id,name,start_time,end_time,tolerance_minutes,working_days,is_overnight,is_default,is_active}`; Department `{id,name,manager,employee_count,is_active}`; Office `{id,name,address,latitude,longitude,gps_radius_meters,is_active}`.

- [ ] **Step 1: Write the failing tests**

`frontend/src/hooks/useShifts.test.js` (the pattern for all 3 list hooks — Departments/Offices tests are written the same way against their own API module, omitted here for brevity of the RED step but implemented identically in Step 3-5):

```js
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
```

`frontend/src/pages/organization/ShiftsPanel.test.jsx`:
```jsx
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ShiftsPanel from './ShiftsPanel';

vi.mock('../../api/shifts', () => ({
  getShifts: vi.fn(),
  createShift: vi.fn(),
  updateShift: vi.fn(),
}));

import { getShifts, createShift } from '../../api/shifts';

describe('ShiftsPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    getShifts.mockResolvedValue([]);
  });

  it('submits the create form with the entered fields', async () => {
    createShift.mockResolvedValue({ id: 'new' });
    render(<ShiftsPanel />);
    await waitFor(() => expect(getShifts).toHaveBeenCalled());

    fireEvent.change(screen.getByLabelText('Tên ca'), { target: { value: 'Ca sáng' } });
    fireEvent.change(screen.getByLabelText('Giờ vào (HH:MM)'), { target: { value: '08:00' } });
    fireEvent.change(screen.getByLabelText('Giờ ra (HH:MM)'), { target: { value: '16:00' } });
    fireEvent.click(screen.getByRole('button', { name: 'Thêm ca làm' }));

    await waitFor(() => {
      expect(createShift).toHaveBeenCalledWith(
        expect.objectContaining({ name: 'Ca sáng', start_time: '08:00', end_time: '16:00', working_days: [1, 2, 3, 4, 5] })
      );
    });
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm run test -- useShifts ShiftsPanel`
Expected: FAIL — modules don't exist yet

- [ ] **Step 3: Create the 3 API modules**

`frontend/src/api/shifts.js`:
```js
import { api } from './client';

export async function getShifts() {
  const { data } = await api.get('/api/shifts');
  return data.data;
}

export async function createShift(payload) {
  const { data } = await api.post('/api/shifts', payload);
  return data.data;
}

export async function updateShift(id, payload) {
  const { data } = await api.patch(`/api/shifts/${id}`, payload);
  return data.data;
}
```

`frontend/src/api/departments.js`:
```js
import { api } from './client';

export async function getDepartments() {
  const { data } = await api.get('/api/departments');
  return data.data;
}

export async function createDepartment(payload) {
  const { data } = await api.post('/api/departments', payload);
  return data.data;
}

export async function updateDepartment(id, payload) {
  const { data } = await api.patch(`/api/departments/${id}`, payload);
  return data.data;
}
```

`frontend/src/api/offices.js`:
```js
import { api } from './client';

export async function getOffices() {
  const { data } = await api.get('/api/offices');
  return data.data;
}

export async function createOffice(payload) {
  const { data } = await api.post('/api/offices', payload);
  return data.data;
}

export async function updateOffice(id, payload) {
  const { data } = await api.patch(`/api/offices/${id}`, payload);
  return data.data;
}
```

- [ ] **Step 4: Create the 3 list hooks**

`frontend/src/hooks/useShifts.js`:
```js
import { useEffect, useState, useCallback } from 'react';
import { getShifts } from '../api/shifts';

export function useShifts() {
  const [shifts, setShifts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getShifts()
      .then(setShifts)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được ca làm'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { shifts, loading, error, refetch };
}
```

`frontend/src/hooks/useDepartments.js`:
```js
import { useEffect, useState, useCallback } from 'react';
import { getDepartments } from '../api/departments';

export function useDepartments() {
  const [departments, setDepartments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getDepartments()
      .then(setDepartments)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được phòng ban'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { departments, loading, error, refetch };
}
```

`frontend/src/hooks/useOffices.js`:
```js
import { useEffect, useState, useCallback } from 'react';
import { getOffices } from '../api/offices';

export function useOffices() {
  const [offices, setOffices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getOffices()
      .then(setOffices)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được cơ sở'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { offices, loading, error, refetch };
}
```

- [ ] **Step 5: Create `frontend/src/pages/organization/ShiftsPanel.jsx`**

```jsx
import { useState } from 'react';
import Input from '../../components/forms/Input';
import Checkbox from '../../components/forms/Checkbox';
import DayChip from '../../components/forms/DayChip';
import Button from '../../components/forms/Button';
import Badge from '../../components/feedback/Badge';
import Table from '../../components/data-display/Table';
import { useShifts } from '../../hooks/useShifts';
import { createShift, updateShift } from '../../api/shifts';

const WEEKDAY_LABELS = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'];
const EMPTY_SHIFT = { name: '', start_time: '', end_time: '', tolerance_minutes: 10, working_days: [1, 2, 3, 4, 5], is_default: false };

function ShiftsPanel() {
  const { shifts, error, refetch } = useShifts();
  const [form, setForm] = useState(EMPTY_SHIFT);
  const [editingId, setEditingId] = useState(null);
  const [saveError, setSaveError] = useState('');

  function toggleDay(day) {
    setForm((f) => ({
      ...f,
      working_days: f.working_days.includes(day) ? f.working_days.filter((d) => d !== day) : [...f.working_days, day].sort(),
    }));
  }

  async function submit() {
    setSaveError('');
    try {
      if (editingId) {
        await updateShift(editingId, form);
      } else {
        await createShift(form);
      }
      setForm(EMPTY_SHIFT);
      setEditingId(null);
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không lưu được ca làm');
    }
  }

  function startEdit(shift) {
    setEditingId(shift.id);
    setForm({
      name: shift.name,
      start_time: shift.start_time,
      end_time: shift.end_time,
      tolerance_minutes: shift.tolerance_minutes,
      working_days: shift.working_days,
      is_default: shift.is_default,
    });
  }

  return (
    <div>
      <div className="bg-white border border-line rounded-xl p-5 mb-4">
        <div className="text-[15.5px] font-bold mb-4">{editingId ? 'Sửa ca làm' : 'Thêm ca làm'}</div>
        <div className="grid grid-cols-2 gap-4 mb-3.5">
          <Input label="Tên ca" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <Input label="Giờ vào (HH:MM)" value={form.start_time} onChange={(e) => setForm({ ...form, start_time: e.target.value })} placeholder="08:30" />
          <Input label="Giờ ra (HH:MM)" value={form.end_time} onChange={(e) => setForm({ ...form, end_time: e.target.value })} placeholder="17:30" />
          <Input
            label="Cho phép trễ (phút)"
            type="number"
            value={form.tolerance_minutes}
            onChange={(e) => setForm({ ...form, tolerance_minutes: Number(e.target.value) })}
          />
        </div>
        <div className="mb-3.5">
          <div className="text-[12.5px] text-ink-400 mb-2 font-semibold">Ngày làm việc</div>
          <div className="flex gap-2">
            {WEEKDAY_LABELS.map((label, i) => (
              <DayChip key={label} label={label} active={form.working_days.includes(i + 1)} onClick={() => toggleDay(i + 1)} />
            ))}
          </div>
        </div>
        <div className="flex items-center justify-between">
          <Checkbox label="Ca mặc định" checked={form.is_default} onChange={(e) => setForm({ ...form, is_default: e.target.checked })} />
          <div className="flex gap-2.5">
            {editingId && (
              <Button variant="secondary" onClick={() => { setEditingId(null); setForm(EMPTY_SHIFT); }}>Huỷ</Button>
            )}
            <Button variant="primary" onClick={submit}>{editingId ? 'Lưu' : 'Thêm ca làm'}</Button>
          </div>
        </div>
        {saveError && <div className="text-[13px] text-danger mt-2">{saveError}</div>}
      </div>
      {error && <div className="text-sm text-danger mb-2">{error}</div>}
      <Table
        rowKey="id"
        columns={[
          { key: 'name', label: 'Tên', render: (s) => <span className="font-semibold">{s.name}</span> },
          { key: 'range', label: 'Giờ', render: (s) => `${s.start_time} - ${s.end_time}` },
          { key: 'tolerance_minutes', label: 'Trễ', render: (s) => `${s.tolerance_minutes}p` },
          { key: 'is_default', label: 'Mặc định', render: (s) => (s.is_default ? 'Có' : '—') },
          { key: 'status', label: 'Trạng thái', render: (s) => <Badge tone={s.is_active ? 'success' : 'neutral'}>{s.is_active ? 'Hoạt động' : 'Ngừng'}</Badge> },
          {
            key: 'actions',
            label: 'Thao tác',
            render: (s) => (
              <div className="flex gap-2">
                <button type="button" onClick={() => startEdit(s)} className="px-3 py-1.5 bg-primary-tint text-primary rounded-md text-xs font-semibold">Sửa</button>
                <button
                  type="button"
                  onClick={() => updateShift(s.id, { is_active: !s.is_active }).then(refetch)}
                  className="px-3 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold"
                >
                  {s.is_active ? 'Ngừng' : 'Kích hoạt'}
                </button>
              </div>
            ),
          },
        ]}
        rows={shifts}
      />
    </div>
  );
}

export default ShiftsPanel;
```

- [ ] **Step 6: Create `frontend/src/pages/organization/DepartmentsPanel.jsx`**

```jsx
import { useState } from 'react';
import Input from '../../components/forms/Input';
import Button from '../../components/forms/Button';
import Badge from '../../components/feedback/Badge';
import Table from '../../components/data-display/Table';
import { useDepartments } from '../../hooks/useDepartments';
import { createDepartment, updateDepartment } from '../../api/departments';

const EMPTY_DEPT = { name: '' };

function DepartmentsPanel() {
  const { departments, error, refetch } = useDepartments();
  const [form, setForm] = useState(EMPTY_DEPT);
  const [editingId, setEditingId] = useState(null);
  const [saveError, setSaveError] = useState('');

  async function submit() {
    setSaveError('');
    try {
      if (editingId) {
        await updateDepartment(editingId, form);
      } else {
        await createDepartment(form);
      }
      setForm(EMPTY_DEPT);
      setEditingId(null);
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không lưu được phòng ban');
    }
  }

  return (
    <div>
      <div className="bg-white border border-line rounded-xl p-5 mb-4">
        <div className="text-[15.5px] font-bold mb-4">{editingId ? 'Sửa phòng ban' : 'Thêm phòng ban'}</div>
        <div className="mb-3.5">
          <Input label="Tên phòng ban" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </div>
        <div className="flex justify-end gap-2.5">
          {editingId && <Button variant="secondary" onClick={() => { setEditingId(null); setForm(EMPTY_DEPT); }}>Huỷ</Button>}
          <Button variant="primary" onClick={submit}>{editingId ? 'Lưu' : 'Thêm phòng ban'}</Button>
        </div>
        {saveError && <div className="text-[13px] text-danger mt-2">{saveError}</div>}
      </div>
      {error && <div className="text-sm text-danger mb-2">{error}</div>}
      <Table
        rowKey="id"
        columns={[
          { key: 'name', label: 'Tên', render: (d) => <span className="font-semibold">{d.name}</span> },
          { key: 'employee_count', label: 'Số NV' },
          { key: 'status', label: 'Trạng thái', render: (d) => <Badge tone={d.is_active ? 'success' : 'neutral'}>{d.is_active ? 'Hoạt động' : 'Ngừng'}</Badge> },
          {
            key: 'actions',
            label: 'Thao tác',
            render: (d) => (
              <div className="flex gap-2">
                <button type="button" onClick={() => { setEditingId(d.id); setForm({ name: d.name }); }} className="px-3 py-1.5 bg-primary-tint text-primary rounded-md text-xs font-semibold">Sửa</button>
                <button
                  type="button"
                  onClick={() => updateDepartment(d.id, { is_active: !d.is_active }).then(refetch)}
                  className="px-3 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold"
                >
                  {d.is_active ? 'Ngừng' : 'Kích hoạt'}
                </button>
              </div>
            ),
          },
        ]}
        rows={departments}
      />
    </div>
  );
}

export default DepartmentsPanel;
```

- [ ] **Step 7: Create `frontend/src/pages/organization/OfficesPanel.jsx`**

```jsx
import { useState } from 'react';
import Input from '../../components/forms/Input';
import Checkbox from '../../components/forms/Checkbox';
import Button from '../../components/forms/Button';
import Badge from '../../components/feedback/Badge';
import Table from '../../components/data-display/Table';
import { useOffices } from '../../hooks/useOffices';
import { createOffice, updateOffice } from '../../api/offices';

const EMPTY_OFFICE = { name: '', address: '', latitude: '', longitude: '', gps_radius_meters: '', is_default: false };

function OfficesPanel() {
  const { offices, error, refetch } = useOffices();
  const [form, setForm] = useState(EMPTY_OFFICE);
  const [editingId, setEditingId] = useState(null);
  const [saveError, setSaveError] = useState('');

  async function submit() {
    setSaveError('');
    try {
      const payload = {
        ...form,
        latitude: form.latitude === '' ? null : Number(form.latitude),
        longitude: form.longitude === '' ? null : Number(form.longitude),
        gps_radius_meters: form.gps_radius_meters === '' ? null : Number(form.gps_radius_meters),
      };
      if (editingId) {
        await updateOffice(editingId, payload);
      } else {
        await createOffice(payload);
      }
      setForm(EMPTY_OFFICE);
      setEditingId(null);
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không lưu được cơ sở');
    }
  }

  return (
    <div>
      <div className="bg-white border border-line rounded-xl p-5 mb-4">
        <div className="text-[15.5px] font-bold mb-4">{editingId ? 'Sửa cơ sở' : 'Thêm cơ sở'}</div>
        <div className="grid grid-cols-2 gap-4 mb-3.5">
          <Input label="Tên cơ sở" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <Input label="Địa chỉ" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
          <Input label="Vĩ độ (lat)" value={form.latitude} onChange={(e) => setForm({ ...form, latitude: e.target.value })} />
          <Input label="Kinh độ (lng)" value={form.longitude} onChange={(e) => setForm({ ...form, longitude: e.target.value })} />
          <Input label="Bán kính GPS (m)" type="number" value={form.gps_radius_meters} onChange={(e) => setForm({ ...form, gps_radius_meters: e.target.value })} />
        </div>
        <div className="flex items-center justify-between">
          <Checkbox label="Cơ sở mặc định" checked={form.is_default} onChange={(e) => setForm({ ...form, is_default: e.target.checked })} />
          <div className="flex gap-2.5">
            {editingId && <Button variant="secondary" onClick={() => { setEditingId(null); setForm(EMPTY_OFFICE); }}>Huỷ</Button>}
            <Button variant="primary" onClick={submit}>{editingId ? 'Lưu' : 'Thêm cơ sở'}</Button>
          </div>
        </div>
        {saveError && <div className="text-[13px] text-danger mt-2">{saveError}</div>}
      </div>
      {error && <div className="text-sm text-danger mb-2">{error}</div>}
      <Table
        rowKey="id"
        columns={[
          { key: 'name', label: 'Tên', render: (o) => <span className="font-semibold">{o.name}</span> },
          { key: 'address', label: 'Địa chỉ' },
          { key: 'gps_radius_meters', label: 'Bán kính (m)' },
          { key: 'status', label: 'Trạng thái', render: (o) => <Badge tone={o.is_active ? 'success' : 'neutral'}>{o.is_active ? 'Hoạt động' : 'Ngừng'}</Badge> },
          {
            key: 'actions',
            label: 'Thao tác',
            render: (o) => (
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setEditingId(o.id);
                    setForm({
                      name: o.name,
                      address: o.address || '',
                      latitude: o.latitude ?? '',
                      longitude: o.longitude ?? '',
                      gps_radius_meters: o.gps_radius_meters ?? '',
                      is_default: false,
                    });
                  }}
                  className="px-3 py-1.5 bg-primary-tint text-primary rounded-md text-xs font-semibold"
                >
                  Sửa
                </button>
                <button
                  type="button"
                  onClick={() => updateOffice(o.id, { is_active: !o.is_active }).then(refetch)}
                  className="px-3 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold"
                >
                  {o.is_active ? 'Ngừng' : 'Kích hoạt'}
                </button>
              </div>
            ),
          },
        ]}
        rows={offices}
      />
    </div>
  );
}

export default OfficesPanel;
```

- [ ] **Step 8: Create `frontend/src/pages/Organization.jsx`**

```jsx
import { useState } from 'react';
import PillTabs from '../components/navigation/PillTabs';
import ShiftsPanel from './organization/ShiftsPanel';
import DepartmentsPanel from './organization/DepartmentsPanel';
import OfficesPanel from './organization/OfficesPanel';

function Organization() {
  const [sub, setSub] = useState('shifts');
  return (
    <div>
      <div className="text-[22px] font-extrabold font-display mb-4.5">Ca làm, Phòng ban & Cơ sở</div>
      <div className="mb-5">
        <PillTabs
          tabs={[
            { id: 'shifts', label: 'Ca làm' },
            { id: 'departments', label: 'Phòng ban' },
            { id: 'offices', label: 'Cơ sở' },
          ]}
          activeId={sub}
          onSelect={setSub}
        />
      </div>
      {sub === 'shifts' && <ShiftsPanel />}
      {sub === 'departments' && <DepartmentsPanel />}
      {sub === 'offices' && <OfficesPanel />}
    </div>
  );
}

export default Organization;
```

- [ ] **Step 9: Run tests to verify they pass**

Run: `cd frontend && npm run test -- useShifts ShiftsPanel`
Expected: 2 passed

- [ ] **Step 10: Add the route — modify `frontend/src/router.jsx`** (add import and one child route entry under `AppShell`'s `children`)

```jsx
import Organization from './pages/Organization';
// ...
{ path: '/organization', element: <Organization /> },
```

- [ ] **Step 11: Run full frontend suite to verify no regressions**

Run: `cd frontend && npm run test`
Expected: all passing

- [ ] **Step 12: Commit**

```bash
git add frontend/src/api/shifts.js frontend/src/api/departments.js frontend/src/api/offices.js frontend/src/hooks/useShifts.js frontend/src/hooks/useDepartments.js frontend/src/hooks/useOffices.js frontend/src/hooks/useShifts.test.js frontend/src/pages/organization frontend/src/pages/Organization.jsx frontend/src/router.jsx
git commit -m "feat: add Organization page (Shifts, Departments, Offices CRUD)"
```

---

# Task 9: Employees page

Consumes `GET /api/employees` (query params `q,dept_id,shift_id,role,is_active,page,per_page`, response `{data:[EmployeeOut], meta:{total,page,per_page}}`), `POST /api/employees` (`EmployeeCreate`: `full_name,email,password,role,job_title,department_id,office_id,shift_id,device_user_id,allow_remote`), `PATCH /api/employees/{id}` (`EmployeeUpdate` — **no** `email`/`password`/`role`, matching the M1 rule that those are immutable via this endpoint), `DELETE /api/employees/{id}` (DIRECTOR-only — button hidden for HR, matching this plan's "UI convenience, not the security boundary" pattern from Task 2), `POST /api/employees/{id}/reset-password`.

**Files:**
- Create: `frontend/src/api/employees.js`
- Create: `frontend/src/hooks/useEmployees.js`
- Create: `frontend/src/pages/Employees.jsx`
- Modify: `frontend/src/router.jsx` (add `/employees`)
- Test: `frontend/src/pages/Employees.test.jsx`

**Interfaces:**
- Produces: `getEmployees(params) -> {employees, meta}`, `createEmployee`, `updateEmployee`, `deleteEmployee`, `resetEmployeePassword` from `api/employees.js`. `useEmployees(params) -> {employees, meta, loading, error, refetch}`.
- Consumes: `useDepartments`, `useShifts`, `useOffices` (Task 8) for filter dropdowns and the create/edit form's selects.

- [ ] **Step 1: Write the failing test — create `frontend/src/pages/Employees.test.jsx`**

```jsx
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Employees from './Employees';
import { useAuthStore } from '../store/authStore';

vi.mock('../api/employees', () => ({
  getEmployees: vi.fn(),
  createEmployee: vi.fn(),
  updateEmployee: vi.fn(),
  deleteEmployee: vi.fn(),
  resetEmployeePassword: vi.fn(),
}));
vi.mock('../api/departments', () => ({ getDepartments: vi.fn() }));
vi.mock('../api/shifts', () => ({ getShifts: vi.fn() }));
vi.mock('../api/offices', () => ({ getOffices: vi.fn() }));

import { getEmployees, createEmployee } from '../api/employees';
import { getDepartments } from '../api/departments';
import { getShifts } from '../api/shifts';
import { getOffices } from '../api/offices';

describe('Employees', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useAuthStore.setState({ user: { id: '1', full_name: 'Director A', role: 'DIRECTOR' }, accessToken: 'tok' });
    getDepartments.mockResolvedValue([{ id: 'd1', name: 'IT', employee_count: 1, is_active: true }]);
    getShifts.mockResolvedValue([]);
    getOffices.mockResolvedValue([]);
    getEmployees.mockResolvedValue({
      employees: [
        {
          id: 'e1', full_name: 'Nguyen Van A', email: 'a@b.com', role: 'EMPLOYEE', job_title: 'Dev',
          department: { id: 'd1', name: 'IT' }, office: null, shift: { id: 's1', name: 'Ca sáng' },
          device_user_id: '007', allow_remote: false, is_active: true,
        },
      ],
      meta: { total: 1, page: 1, per_page: 50 },
    });
  });

  it('renders the employee list and opens the create modal', async () => {
    render(<Employees />);
    expect(await screen.findByText('Nguyen Van A')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '+ Thêm nhân viên' }));
    expect(screen.getByText('Thêm nhân viên')).toBeInTheDocument();
  });

  it('submits the create form', async () => {
    createEmployee.mockResolvedValue({ id: 'new' });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByRole('button', { name: '+ Thêm nhân viên' }));
    fireEvent.change(screen.getByLabelText('Họ tên'), { target: { value: 'Tran Thi B' } });
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'b@c.com' } });
    fireEvent.change(screen.getByLabelText('Mật khẩu'), { target: { value: 'secret123' } });
    fireEvent.click(screen.getByRole('button', { name: 'Lưu' }));

    await waitFor(() => {
      expect(createEmployee).toHaveBeenCalledWith(
        expect.objectContaining({ full_name: 'Tran Thi B', email: 'b@c.com', password: 'secret123', role: 'EMPLOYEE' })
      );
    });
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm run test -- Employees`
Expected: FAIL — `Cannot find module './Employees'`

- [ ] **Step 3: Create `frontend/src/api/employees.js`**

```js
import { api } from './client';

export async function getEmployees(params) {
  const { data } = await api.get('/api/employees', { params });
  return { employees: data.data, meta: data.meta };
}

export async function createEmployee(payload) {
  const { data } = await api.post('/api/employees', payload);
  return data.data;
}

export async function updateEmployee(id, payload) {
  const { data } = await api.patch(`/api/employees/${id}`, payload);
  return data.data;
}

export async function deleteEmployee(id) {
  const { data } = await api.delete(`/api/employees/${id}`);
  return data.data;
}

export async function resetEmployeePassword(id) {
  const { data } = await api.post(`/api/employees/${id}/reset-password`);
  return data.data;
}
```

- [ ] **Step 4: Create `frontend/src/hooks/useEmployees.js`**

```js
import { useEffect, useState, useCallback } from 'react';
import { getEmployees } from '../api/employees';

export function useEmployees(params) {
  const [employees, setEmployees] = useState([]);
  const [meta, setMeta] = useState({ total: 0, page: 1, per_page: 50 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getEmployees(params)
      .then(({ employees, meta }) => {
        setEmployees(employees);
        setMeta(meta);
      })
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được nhân viên'))
      .finally(() => setLoading(false));
  }, [params.q, params.dept_id, params.role, params.page]);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { employees, meta, loading, error, refetch };
}
```

- [ ] **Step 5: Create `frontend/src/pages/Employees.jsx`**

```jsx
import { useState } from 'react';
import Input from '../components/forms/Input';
import Select from '../components/forms/Select';
import Checkbox from '../components/forms/Checkbox';
import Button from '../components/forms/Button';
import Badge from '../components/feedback/Badge';
import Modal from '../components/overlays/Modal';
import Table from '../components/data-display/Table';
import { useEmployees } from '../hooks/useEmployees';
import { useDepartments } from '../hooks/useDepartments';
import { useShifts } from '../hooks/useShifts';
import { useOffices } from '../hooks/useOffices';
import { createEmployee, updateEmployee, deleteEmployee, resetEmployeePassword } from '../api/employees';
import { useAuthStore } from '../store/authStore';

const ROLE_TONE = { DIRECTOR: 'info', HR: 'warning', EMPLOYEE: 'neutral', GUARD: 'neutral' };
const EMPTY_CREATE = {
  full_name: '', email: '', password: '', role: 'EMPLOYEE', job_title: '',
  department_id: '', office_id: '', shift_id: '', device_user_id: '', allow_remote: false,
};

function Employees() {
  const [q, setQ] = useState('');
  const [deptFilter, setDeptFilter] = useState('all');
  const [roleFilter, setRoleFilter] = useState('all');
  const currentRole = useAuthStore((s) => s.user?.role);

  const params = {
    q: q || undefined,
    dept_id: deptFilter === 'all' ? undefined : deptFilter,
    role: roleFilter === 'all' ? undefined : roleFilter,
    page: 1,
  };
  const { employees, error, refetch } = useEmployees(params);
  const { departments } = useDepartments();
  const { shifts } = useShifts();
  const { offices } = useOffices();

  const [open, setOpen] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState(EMPTY_CREATE);
  const [saveError, setSaveError] = useState('');
  const [resetMessage, setResetMessage] = useState('');

  function openCreate() {
    setEditingId(null);
    setForm(EMPTY_CREATE);
    setSaveError('');
    setOpen(true);
  }

  function openEdit(emp) {
    setEditingId(emp.id);
    setForm({
      full_name: emp.full_name,
      email: emp.email,
      password: '',
      role: emp.role,
      job_title: emp.job_title || '',
      department_id: emp.department?.id || '',
      office_id: emp.office?.id || '',
      shift_id: emp.shift?.id || '',
      device_user_id: emp.device_user_id || '',
      allow_remote: emp.allow_remote,
    });
    setSaveError('');
    setOpen(true);
  }

  async function submit() {
    setSaveError('');
    try {
      if (editingId) {
        await updateEmployee(editingId, {
          full_name: form.full_name,
          job_title: form.job_title || null,
          department_id: form.department_id || null,
          office_id: form.office_id || null,
          shift_id: form.shift_id || null,
          device_user_id: form.device_user_id || null,
          allow_remote: form.allow_remote,
        });
      } else {
        await createEmployee({
          full_name: form.full_name,
          email: form.email,
          password: form.password,
          role: form.role,
          job_title: form.job_title || null,
          department_id: form.department_id || null,
          office_id: form.office_id || null,
          shift_id: form.shift_id || null,
          device_user_id: form.device_user_id || null,
          allow_remote: form.allow_remote,
        });
      }
      setOpen(false);
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không lưu được nhân viên');
    }
  }

  async function handleResetPassword(id) {
    setResetMessage('');
    try {
      const result = await resetEmployeePassword(id);
      setResetMessage(`Mật khẩu tạm thời: ${result.temp_password}`);
    } catch (err) {
      setResetMessage(err.response?.data?.error?.message || 'Không đặt lại được mật khẩu');
    }
  }

  return (
    <div>
      <div className="flex justify-between items-center mb-4.5">
        <div className="text-[22px] font-extrabold font-display">Nhân viên</div>
        <Button variant="primary" onClick={openCreate}>+ Thêm nhân viên</Button>
      </div>

      <div className="bg-white border border-line rounded-xl p-5 mb-4">
        <div className="text-[12.5px] font-bold text-ink-400 mb-2.5">BỘ LỌC</div>
        <div className="grid grid-cols-3 gap-3.5">
          <Input label="Tìm kiếm" placeholder="Tên, chức danh..." value={q} onChange={(e) => setQ(e.target.value)} />
          <Select
            label="Phòng ban"
            value={deptFilter}
            onChange={(e) => setDeptFilter(e.target.value)}
            options={[{ value: 'all', label: 'Tất cả' }, ...departments.map((d) => ({ value: d.id, label: d.name }))]}
          />
          <Select
            label="Vai trò"
            value={roleFilter}
            onChange={(e) => setRoleFilter(e.target.value)}
            options={[{ value: 'all', label: 'Tất cả' }, { value: 'HR', label: 'HR' }, { value: 'EMPLOYEE', label: 'Employee' }]}
          />
        </div>
      </div>

      {error && <div className="text-sm text-danger mb-2">{error}</div>}
      {resetMessage && <div className="text-sm text-primary mb-2">{resetMessage}</div>}

      <Table
        rowKey="id"
        columns={[
          { key: 'full_name', label: 'Họ tên', render: (e) => <span className="font-semibold">{e.full_name}</span> },
          { key: 'department', label: 'Phòng ban', render: (e) => e.department?.name || '—' },
          { key: 'shift', label: 'Ca', render: (e) => e.shift?.name || '—' },
          { key: 'job_title', label: 'Chức danh', render: (e) => e.job_title || '—' },
          { key: 'allow_remote', label: 'Remote', render: (e) => (e.allow_remote ? <span className="text-primary font-semibold">Có</span> : <span className="text-ink-400">—</span>) },
          { key: 'role', label: 'Vai trò', render: (e) => <Badge tone={ROLE_TONE[e.role] || 'neutral'}>{e.role}</Badge> },
          {
            key: 'actions',
            label: 'Thao tác',
            render: (e) => (
              <div className="flex gap-2">
                <button type="button" onClick={() => openEdit(e)} className="px-3 py-1.5 bg-primary-tint text-primary rounded-md text-xs font-semibold">Sửa</button>
                <button type="button" onClick={() => handleResetPassword(e.id)} className="px-3 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold">Đặt lại MK</button>
                {currentRole === 'DIRECTOR' && (
                  <button type="button" onClick={() => deleteEmployee(e.id).then(refetch)} className="px-3 py-1.5 bg-danger-tint text-danger rounded-md text-xs font-semibold">Vô hiệu hóa</button>
                )}
              </div>
            ),
          },
        ]}
        rows={employees}
      />

      <Modal
        open={open}
        title={editingId ? 'Sửa nhân viên' : 'Thêm nhân viên'}
        onClose={() => setOpen(false)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setOpen(false)}>Huỷ</Button>
            <Button variant="primary" onClick={submit}>Lưu</Button>
          </>
        }
      >
        <div className="grid grid-cols-2 gap-3.5 min-w-[420px]">
          <Input label="Họ tên" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          {!editingId && (
            <>
              <Input label="Email" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
              <Input label="Mật khẩu" type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
              <Select
                label="Vai trò"
                value={form.role}
                onChange={(e) => setForm({ ...form, role: e.target.value })}
                options={[{ value: 'EMPLOYEE', label: 'Employee' }, { value: 'HR', label: 'HR' }, { value: 'GUARD', label: 'Guard' }, { value: 'DIRECTOR', label: 'Director' }]}
              />
            </>
          )}
          <Input label="Mã nhân viên (Device ID)" value={form.device_user_id} onChange={(e) => setForm({ ...form, device_user_id: e.target.value })} />
          <Input label="Chức danh" value={form.job_title} onChange={(e) => setForm({ ...form, job_title: e.target.value })} />
          <Select
            label="Phòng ban"
            value={form.department_id}
            onChange={(e) => setForm({ ...form, department_id: e.target.value })}
            options={[{ value: '', label: '—' }, ...departments.map((d) => ({ value: d.id, label: d.name }))]}
          />
          <Select
            label="Ca làm"
            value={form.shift_id}
            onChange={(e) => setForm({ ...form, shift_id: e.target.value })}
            options={[{ value: '', label: '—' }, ...shifts.map((s) => ({ value: s.id, label: s.name }))]}
          />
          <Select
            label="Cơ sở"
            value={form.office_id}
            onChange={(e) => setForm({ ...form, office_id: e.target.value })}
            options={[{ value: '', label: '—' }, ...offices.map((o) => ({ value: o.id, label: o.name }))]}
          />
          <Checkbox label="Cho phép chấm công remote" checked={form.allow_remote} onChange={(e) => setForm({ ...form, allow_remote: e.target.checked })} />
        </div>
        {saveError && <div className="text-[13px] text-danger mt-3">{saveError}</div>}
      </Modal>
    </div>
  );
}

export default Employees;
```

- [ ] **Step 6: Run test to verify it passes**

Run: `cd frontend && npm run test -- Employees`
Expected: 2 passed

- [ ] **Step 7: Add the route — modify `frontend/src/router.jsx`**

```jsx
import Employees from './pages/Employees';
// ...
{ path: '/employees', element: <Employees /> },
```

- [ ] **Step 8: Run full frontend suite to verify no regressions**

Run: `cd frontend && npm run test`
Expected: all passing

- [ ] **Step 9: Commit**

```bash
git add frontend/src/api/employees.js frontend/src/hooks/useEmployees.js frontend/src/pages/Employees.jsx frontend/src/pages/Employees.test.jsx frontend/src/router.jsx
git commit -m "feat: add Employees page (CRUD, reset password, soft delete)"
```

---

# Task 10: Calendar page

Consumes `GET /api/attendance/calendar` (params `month,year,dept_id,shift_id,emp_id`, response from `attendance_service.get_calendar`: `{month, year, working_days:[1..31], employees:[{id,full_name,department,shift,calendar:{"YYYY-MM-DD":{id,status}}}]}`), `GET /api/attendance/{id}` and `PATCH /api/attendance/{id}` for the click-to-edit modal (response shape from `attendance_service.get_attendance_detail`: `{id,employee:{id,full_name},shift:{name,start_time,end_time},date,check_in_time,check_out_time,status,type,device,note}`).

**Critical detail:** the edit modal uses `<input type="datetime-local">`, which yields a browser-local (no offset) string like `"2026-07-22T08:30"`. `new Date(value).toISOString()` converts it to a proper UTC-offset ISO string before sending — required because the backend's `AttendanceEditRequest` validator (`backend/app/schemas/attendance.py`) rejects offset-naive datetimes with a 422. Sending the raw `datetime-local` string unconverted would trip that validator.

**Files:**
- Create: `frontend/src/api/attendance.js` (this task creates the file; Task 11 appends to it)
- Create: `frontend/src/hooks/useAttendanceCalendar.js`
- Create: `frontend/src/pages/Calendar.jsx`
- Modify: `frontend/src/router.jsx` (add `/calendar`)
- Test: `frontend/src/pages/Calendar.test.jsx`

**Interfaces:**
- Produces: `getCalendar(month, year, filters) -> {month,year,working_days,employees}`, `getAttendanceDetail(id) -> detail`, `patchAttendanceRecord(id, payload) -> {id,status,note}` in `api/attendance.js`. **Task 11 appends** `getDailyAttendance`/`postManualAttendance` to this same file — do not restructure it.
- Consumes: `useDepartments`, `useShifts`, `useEmployees` (Tasks 8-9) for the filter dropdowns.

- [ ] **Step 1: Write the failing test — create `frontend/src/pages/Calendar.test.jsx`**

```jsx
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Calendar from './Calendar';

vi.mock('../api/attendance', () => ({
  getCalendar: vi.fn(),
  getAttendanceDetail: vi.fn(),
  patchAttendanceRecord: vi.fn(),
}));
vi.mock('../api/departments', () => ({ getDepartments: vi.fn() }));
vi.mock('../api/shifts', () => ({ getShifts: vi.fn() }));
vi.mock('../api/employees', () => ({ getEmployees: vi.fn() }));

import { getCalendar, getAttendanceDetail, patchAttendanceRecord } from '../api/attendance';
import { getDepartments } from '../api/departments';
import { getShifts } from '../api/shifts';
import { getEmployees } from '../api/employees';

describe('Calendar', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    getDepartments.mockResolvedValue([]);
    getShifts.mockResolvedValue([]);
    getEmployees.mockResolvedValue({ employees: [], meta: { total: 0, page: 1, per_page: 200 } });
    getCalendar.mockResolvedValue({
      month: 7,
      year: 2026,
      working_days: [1, 2],
      employees: [
        { id: 'e1', full_name: 'Nguyen Van A', department: 'IT', shift: 'Ca sáng', calendar: { '2026-07-01': { id: 'r1', status: 'on_time' } } },
      ],
    });
  });

  it('renders the grid with employee rows and status codes', async () => {
    render(<Calendar />);
    expect(await screen.findByText('Nguyen Van A')).toBeInTheDocument();
    expect(screen.getByText('ĐG')).toBeInTheDocument();
  });

  it('opens the detail modal and saves an edit', async () => {
    getAttendanceDetail.mockResolvedValue({
      id: 'r1', employee: { id: 'e1', full_name: 'Nguyen Van A' }, shift: { name: 'Ca sáng', start_time: '08:00', end_time: '17:00' },
      date: '2026-07-01', check_in_time: '2026-07-01T01:10:00+00:00', check_out_time: null, status: 'on_time', type: 'onsite', device: null, note: '',
    });
    patchAttendanceRecord.mockResolvedValue({ id: 'r1', status: 'on_time', note: 'Đi công tác' });

    render(<Calendar />);
    await screen.findByText('Nguyen Van A');
    fireEvent.click(screen.getByText('ĐG'));

    expect(await screen.findByText('Chi tiết chấm công')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Ghi chú'), { target: { value: 'Đi công tác' } });
    fireEvent.click(screen.getByRole('button', { name: 'Lưu' }));

    await waitFor(() => {
      expect(patchAttendanceRecord).toHaveBeenCalledWith('r1', expect.objectContaining({ note: 'Đi công tác' }));
    });
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm run test -- Calendar`
Expected: FAIL — `Cannot find module './Calendar'`

- [ ] **Step 3: Create `frontend/src/api/attendance.js`**

```js
import { api } from './client';

export async function getCalendar(month, year, filters = {}) {
  const { data } = await api.get('/api/attendance/calendar', { params: { month, year, ...filters } });
  return data.data;
}

export async function getAttendanceDetail(id) {
  const { data } = await api.get(`/api/attendance/${id}`);
  return data.data;
}

export async function patchAttendanceRecord(id, payload) {
  const { data } = await api.patch(`/api/attendance/${id}`, payload);
  return data.data;
}
```

- [ ] **Step 4: Create `frontend/src/hooks/useAttendanceCalendar.js`**

```js
import { useEffect, useState, useCallback } from 'react';
import { getCalendar } from '../api/attendance';

export function useAttendanceCalendar(month, year, filters) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getCalendar(month, year, filters)
      .then(setData)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được lịch chấm công'))
      .finally(() => setLoading(false));
  }, [month, year, filters.dept_id, filters.shift_id, filters.emp_id]);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { data, loading, error, refetch };
}
```

- [ ] **Step 5: Create `frontend/src/pages/Calendar.jsx`**

```jsx
import { useState } from 'react';
import Select from '../components/forms/Select';
import Modal from '../components/overlays/Modal';
import Button from '../components/forms/Button';
import { useAttendanceCalendar } from '../hooks/useAttendanceCalendar';
import { useDepartments } from '../hooks/useDepartments';
import { useShifts } from '../hooks/useShifts';
import { useEmployees } from '../hooks/useEmployees';
import { getAttendanceDetail, patchAttendanceRecord } from '../api/attendance';

const STATUS_META = {
  on_time: { code: 'ĐG', label: 'Đúng giờ', className: 'bg-success-tint text-[#1B7A34]' },
  late: { code: 'M', label: 'Muộn', className: 'bg-warning-tint text-[#8A6D1A]' },
  absent: { code: 'V', label: 'Vắng', className: 'bg-danger-tint text-danger' },
  incomplete: { code: '!', label: 'Chưa hoàn tất', className: 'bg-surface-sunken text-ink-600' },
  manual: { code: 'T', label: 'Chấm tay', className: 'bg-info-tint text-info' },
};

function daysInMonth(month, year) {
  return new Date(year, month, 0).getDate();
}

function Calendar() {
  const today = new Date();
  const [month, setMonth] = useState(today.getMonth() + 1);
  const [year, setYear] = useState(today.getFullYear());
  const [deptFilter, setDeptFilter] = useState('all');
  const [shiftFilter, setShiftFilter] = useState('all');
  const [empFilter, setEmpFilter] = useState('all');
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [editCheckIn, setEditCheckIn] = useState('');
  const [editCheckOut, setEditCheckOut] = useState('');
  const [editNote, setEditNote] = useState('');
  const [saveError, setSaveError] = useState('');

  const filters = {
    dept_id: deptFilter === 'all' ? undefined : deptFilter,
    shift_id: shiftFilter === 'all' ? undefined : shiftFilter,
    emp_id: empFilter === 'all' ? undefined : empFilter,
  };
  const { data, loading, error, refetch } = useAttendanceCalendar(month, year, filters);
  const { departments } = useDepartments();
  const { shifts } = useShifts();
  const { employees } = useEmployees({ page: 1, per_page: 200 });

  const totalDays = data ? daysInMonth(month, year) : 0;
  const dayHeaders = Array.from({ length: totalDays }, (_, i) => i + 1);

  function shiftMonth(delta) {
    let m = month + delta;
    let y = year;
    if (m < 1) { m = 12; y -= 1; }
    if (m > 12) { m = 1; y += 1; }
    setMonth(m);
    setYear(y);
  }

  async function openCell(recordId) {
    if (!recordId) return;
    setSelectedId(recordId);
    const d = await getAttendanceDetail(recordId);
    setDetail(d);
    setEditCheckIn(d.check_in_time ? d.check_in_time.slice(0, 16) : '');
    setEditCheckOut(d.check_out_time ? d.check_out_time.slice(0, 16) : '');
    setEditNote(d.note || '');
    setSaveError('');
  }

  function closeModal() {
    setSelectedId(null);
    setDetail(null);
  }

  async function saveEdit() {
    setSaveError('');
    try {
      await patchAttendanceRecord(selectedId, {
        check_in_time: editCheckIn ? new Date(editCheckIn).toISOString() : null,
        check_out_time: editCheckOut ? new Date(editCheckOut).toISOString() : null,
        note: editNote,
      });
      closeModal();
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không lưu được thay đổi');
    }
  }

  if (loading || !data) return <div className="text-sm text-ink-400">Đang tải...</div>;
  if (error) return <div className="text-sm text-danger">{error}</div>;

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <div className="text-[22px] font-extrabold font-display">Lịch chấm công</div>
        <div className="flex items-center gap-2.5">
          <button type="button" onClick={() => shiftMonth(-1)} className="w-[30px] h-[30px] rounded-lg border border-line flex items-center justify-center bg-white">‹</button>
          <div className="font-bold text-sm w-[70px] text-center">{month.toString().padStart(2, '0')}/{year}</div>
          <button type="button" onClick={() => shiftMonth(1)} className="w-[30px] h-[30px] rounded-lg border border-line flex items-center justify-center bg-white">›</button>
        </div>
      </div>

      <div className="bg-white border border-line rounded-xl p-4.5 mb-3.5">
        <div className="text-[12.5px] font-bold text-ink-400 mb-2.5">BỘ LỌC</div>
        <div className="grid grid-cols-3 gap-3.5">
          <Select label="Phòng ban" value={deptFilter} onChange={(e) => setDeptFilter(e.target.value)} options={[{ value: 'all', label: 'Tất cả' }, ...departments.map((d) => ({ value: d.id, label: d.name }))]} />
          <Select label="Ca làm" value={shiftFilter} onChange={(e) => setShiftFilter(e.target.value)} options={[{ value: 'all', label: 'Tất cả' }, ...shifts.map((s) => ({ value: s.id, label: s.name }))]} />
          <Select label="Nhân viên" value={empFilter} onChange={(e) => setEmpFilter(e.target.value)} options={[{ value: 'all', label: 'Tất cả' }, ...employees.map((e) => ({ value: e.id, label: e.full_name }))]} />
        </div>
      </div>

      <div className="flex items-center gap-4 mb-3 flex-wrap">
        {Object.values(STATUS_META).map((m) => (
          <div key={m.code} className="flex items-center gap-1.5 text-xs text-ink-600">
            <span className={`w-5 h-[18px] rounded-[5px] flex items-center justify-center font-bold text-[11px] ${m.className}`}>{m.code}</span>
            <span>{m.label}</span>
          </div>
        ))}
      </div>

      <div className="bg-white border border-line rounded-xl overflow-auto">
        <div className="min-w-max">
          <div className="grid sticky top-0 bg-white z-10 border-b border-surface-sunken" style={{ gridTemplateColumns: `190px repeat(${totalDays}, 32px)` }}>
            <div className="px-3.5 py-2.5 text-xs font-bold text-ink-400">Nhân viên</div>
            {dayHeaders.map((d) => (
              <div key={d} className="py-2.5 text-[11.5px] font-semibold text-ink-400 text-center">{d}</div>
            ))}
          </div>
          {data.employees.map((emp) => (
            <div key={emp.id} className="grid border-b border-surface-sunken items-center" style={{ gridTemplateColumns: `190px repeat(${totalDays}, 32px)` }}>
              <div className="px-3.5 py-2.5">
                <div className="font-semibold text-[13px]">{emp.full_name}</div>
                <div className="text-[11.5px] text-ink-400">{emp.department || '—'} · {emp.shift || '—'}</div>
              </div>
              {dayHeaders.map((d) => {
                const dateKey = `${year}-${String(month).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
                const cell = emp.calendar[dateKey];
                const meta = cell ? STATUS_META[cell.status] : null;
                return (
                  <div key={d} onClick={() => cell?.id && openCell(cell.id)} className={`text-center py-1.5 ${cell?.id ? 'cursor-pointer' : ''}`}>
                    {meta && (
                      <span className={`inline-flex w-6 h-5 rounded-[5px] items-center justify-center text-[10.5px] font-bold ${meta.className}`}>{meta.code}</span>
                    )}
                  </div>
                );
              })}
            </div>
          ))}
        </div>
      </div>

      <Modal
        open={!!selectedId && !!detail}
        title="Chi tiết chấm công"
        onClose={closeModal}
        footer={
          <>
            <Button variant="secondary" onClick={closeModal}>Đóng</Button>
            <Button variant="primary" onClick={saveEdit}>Lưu</Button>
          </>
        }
      >
        {detail && (
          <div className="flex flex-col gap-3.5 min-w-[380px]">
            <div className="text-[13.5px]">
              <span className="font-semibold">{detail.employee.full_name}</span>
              <span className="text-ink-400"> · {detail.shift?.name}</span>
            </div>
            <label className="flex flex-col gap-1.5">
              <span className="text-[12.5px] font-semibold text-ink-400">Giờ vào</span>
              <input type="datetime-local" value={editCheckIn} onChange={(e) => setEditCheckIn(e.target.value)} className="px-3 py-2.5 rounded-lg border border-line text-[13.5px]" />
            </label>
            <label className="flex flex-col gap-1.5">
              <span className="text-[12.5px] font-semibold text-ink-400">Giờ ra</span>
              <input type="datetime-local" value={editCheckOut} onChange={(e) => setEditCheckOut(e.target.value)} className="px-3 py-2.5 rounded-lg border border-line text-[13.5px]" />
            </label>
            <label className="flex flex-col gap-1.5">
              <span className="text-[12.5px] font-semibold text-ink-400">Ghi chú</span>
              <input type="text" value={editNote} onChange={(e) => setEditNote(e.target.value)} className="px-3 py-2.5 rounded-lg border border-line text-[13.5px]" />
            </label>
            {saveError && <div className="text-[13px] text-danger">{saveError}</div>}
          </div>
        )}
      </Modal>
    </div>
  );
}

export default Calendar;
```

- [ ] **Step 6: Run test to verify it passes**

Run: `cd frontend && npm run test -- Calendar`
Expected: 2 passed

- [ ] **Step 7: Add the route — modify `frontend/src/router.jsx`**

```jsx
import Calendar from './pages/Calendar';
// ...
{ path: '/calendar', element: <Calendar /> },
```

- [ ] **Step 8: Run full frontend suite to verify no regressions**

Run: `cd frontend && npm run test`
Expected: all passing

- [ ] **Step 9: Commit**

```bash
git add frontend/src/api/attendance.js frontend/src/hooks/useAttendanceCalendar.js frontend/src/pages/Calendar.jsx frontend/src/pages/Calendar.test.jsx frontend/src/router.jsx
git commit -m "feat: add Calendar page (monthly grid + record detail/edit modal)"
```

---

# Task 11: Attendance Daily page

Consumes `GET /api/attendance/daily` (params `date,dept_id,shift_id,status,page,per_page`, response `{data:[row], meta:{total,page,per_page}}`, row shape from `_attendance_rows_for_date`: `{id, employee:{id,full_name,department}, shift:{name,start_time}|null, date, check_in_time, check_out_time, status, type}` — `id`/`check_in_time`/`check_out_time`/`type` are `null` for a synthesized absent day with no real record), `POST /api/attendance/manual` (`AttendanceManualCreate`: `employee_id,shift_id,date,check_in_time,check_out_time,note`).

**Files:**
- Modify: `frontend/src/api/attendance.js` (append `getDailyAttendance`, `postManualAttendance` — **do not** restructure the file Task 10 created)
- Create: `frontend/src/hooks/useAttendanceDaily.js`
- Create: `frontend/src/pages/AttendanceDaily.jsx`
- Modify: `frontend/src/router.jsx` (add `/attendance`)
- Test: `frontend/src/pages/AttendanceDaily.test.jsx`

**Interfaces:**
- Produces: `getDailyAttendance(params) -> {rows, meta}`, `postManualAttendance(payload) -> {id,status,type}` appended to `api/attendance.js`.
- Consumes: `useDepartments`, `useShifts`, `useEmployees` (Tasks 8-9) for filters and the manual-entry form's selects.

- [ ] **Step 1: Write the failing test — create `frontend/src/pages/AttendanceDaily.test.jsx`**

```jsx
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import AttendanceDaily from './AttendanceDaily';

vi.mock('../api/attendance', () => ({
  getDailyAttendance: vi.fn(),
  postManualAttendance: vi.fn(),
}));
vi.mock('../api/departments', () => ({ getDepartments: vi.fn() }));
vi.mock('../api/shifts', () => ({ getShifts: vi.fn() }));
vi.mock('../api/employees', () => ({ getEmployees: vi.fn() }));

import { getDailyAttendance, postManualAttendance } from '../api/attendance';
import { getDepartments } from '../api/departments';
import { getShifts } from '../api/shifts';
import { getEmployees } from '../api/employees';

describe('AttendanceDaily', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    getDepartments.mockResolvedValue([]);
    getShifts.mockResolvedValue([{ id: 's1', name: 'Ca sáng' }]);
    getEmployees.mockResolvedValue({ employees: [{ id: 'e1', full_name: 'Nguyen Van A' }], meta: { total: 1, page: 1, per_page: 200 } });
    getDailyAttendance.mockResolvedValue({
      rows: [
        { id: 'r1', employee: { id: 'e1', full_name: 'Nguyen Van A', department: 'IT' }, shift: { name: 'Ca sáng', start_time: '08:00' }, date: '2026-07-22', check_in_time: '2026-07-22T01:10:00+00:00', check_out_time: null, status: 'incomplete', type: 'onsite' },
      ],
      meta: { total: 1, page: 1, per_page: 50 },
    });
  });

  it('renders the daily attendance table', async () => {
    render(<AttendanceDaily />);
    expect(await screen.findByText('Nguyen Van A')).toBeInTheDocument();
  });

  it('submits the manual-entry form', async () => {
    postManualAttendance.mockResolvedValue({ id: 'new', status: 'incomplete', type: 'manual' });
    render(<AttendanceDaily />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByRole('button', { name: '+ Tạo thủ công' }));
    fireEvent.change(screen.getByLabelText('Nhân viên'), { target: { value: 'e1' } });
    fireEvent.change(screen.getByLabelText('Ca làm'), { target: { value: 's1' } });
    fireEvent.change(screen.getByLabelText('Ngày'), { target: { value: '2026-07-22' } });
    fireEvent.click(screen.getByRole('button', { name: 'Lưu' }));

    await waitFor(() => {
      expect(postManualAttendance).toHaveBeenCalledWith(
        expect.objectContaining({ employee_id: 'e1', shift_id: 's1', date: '2026-07-22' })
      );
    });
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm run test -- AttendanceDaily`
Expected: FAIL — `Cannot find module './AttendanceDaily'`

- [ ] **Step 3: Append to `frontend/src/api/attendance.js`**

```js
export async function getDailyAttendance(params) {
  const { data } = await api.get('/api/attendance/daily', { params });
  return { rows: data.data, meta: data.meta };
}

export async function postManualAttendance(payload) {
  const { data } = await api.post('/api/attendance/manual', payload);
  return data.data;
}
```

- [ ] **Step 4: Create `frontend/src/hooks/useAttendanceDaily.js`**

```js
import { useEffect, useState, useCallback } from 'react';
import { getDailyAttendance } from '../api/attendance';

export function useAttendanceDaily(params) {
  const [rows, setRows] = useState([]);
  const [meta, setMeta] = useState({ total: 0, page: 1, per_page: 50 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getDailyAttendance(params)
      .then(({ rows, meta }) => {
        setRows(rows);
        setMeta(meta);
      })
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được chấm công'))
      .finally(() => setLoading(false));
  }, [params.date, params.dept_id, params.shift_id, params.status, params.page]);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { rows, meta, loading, error, refetch };
}
```

- [ ] **Step 5: Create `frontend/src/pages/AttendanceDaily.jsx`**

```jsx
import { useState } from 'react';
import Select from '../components/forms/Select';
import Input from '../components/forms/Input';
import Button from '../components/forms/Button';
import Badge from '../components/feedback/Badge';
import Modal from '../components/overlays/Modal';
import Table from '../components/data-display/Table';
import { useAttendanceDaily } from '../hooks/useAttendanceDaily';
import { useDepartments } from '../hooks/useDepartments';
import { useShifts } from '../hooks/useShifts';
import { useEmployees } from '../hooks/useEmployees';
import { postManualAttendance } from '../api/attendance';

const STATUS_BADGE = {
  on_time: { tone: 'success', label: 'Đúng giờ' },
  late: { tone: 'warning', label: 'Muộn' },
  absent: { tone: 'danger', label: 'Vắng' },
  incomplete: { tone: 'neutral', label: 'Chưa hoàn tất' },
  manual: { tone: 'info', label: 'Chấm tay' },
};

function todayIso() {
  return new Date().toISOString().slice(0, 10);
}

const EMPTY_MANUAL = { employee_id: '', shift_id: '', date: todayIso(), check_in_time: '', check_out_time: '', note: '' };

function AttendanceDaily() {
  const [date, setDate] = useState(todayIso());
  const [deptFilter, setDeptFilter] = useState('all');
  const [shiftFilter, setShiftFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');

  const params = {
    date,
    dept_id: deptFilter === 'all' ? undefined : deptFilter,
    shift_id: shiftFilter === 'all' ? undefined : shiftFilter,
    status: statusFilter === 'all' ? undefined : statusFilter,
    page: 1,
  };
  const { rows, error, refetch } = useAttendanceDaily(params);
  const { departments } = useDepartments();
  const { shifts } = useShifts();
  const { employees } = useEmployees({ page: 1, per_page: 200 });

  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(EMPTY_MANUAL);
  const [saveError, setSaveError] = useState('');

  function openCreate() {
    setForm(EMPTY_MANUAL);
    setSaveError('');
    setOpen(true);
  }

  async function submit() {
    setSaveError('');
    try {
      await postManualAttendance({
        employee_id: form.employee_id,
        shift_id: form.shift_id,
        date: form.date,
        check_in_time: form.check_in_time ? new Date(form.check_in_time).toISOString() : null,
        check_out_time: form.check_out_time ? new Date(form.check_out_time).toISOString() : null,
        note: form.note || null,
      });
      setOpen(false);
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không lưu được bản ghi');
    }
  }

  return (
    <div>
      <div className="flex justify-between items-center mb-4.5">
        <div className="text-[22px] font-extrabold font-display">Chấm công</div>
        <Button variant="primary" onClick={openCreate}>+ Tạo thủ công</Button>
      </div>

      <div className="bg-white border border-line rounded-xl p-5 mb-4">
        <div className="text-[12.5px] font-bold text-ink-400 mb-2.5">BỘ LỌC</div>
        <div className="grid grid-cols-4 gap-3.5">
          <label className="flex flex-col gap-1.5">
            <span className="text-[12.5px] font-semibold text-ink-400">Ngày</span>
            <input type="date" value={date} onChange={(e) => setDate(e.target.value)} className="px-3 py-2.5 rounded-lg border border-line text-[13.5px]" />
          </label>
          <Select label="Phòng ban" value={deptFilter} onChange={(e) => setDeptFilter(e.target.value)} options={[{ value: 'all', label: 'Tất cả' }, ...departments.map((d) => ({ value: d.id, label: d.name }))]} />
          <Select label="Ca làm" value={shiftFilter} onChange={(e) => setShiftFilter(e.target.value)} options={[{ value: 'all', label: 'Tất cả' }, ...shifts.map((s) => ({ value: s.id, label: s.name }))]} />
          <Select
            label="Trạng thái"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            options={[
              { value: 'all', label: 'Tất cả' },
              { value: 'on_time', label: 'Đúng giờ' },
              { value: 'late', label: 'Muộn' },
              { value: 'absent', label: 'Vắng' },
              { value: 'incomplete', label: 'Chưa hoàn tất' },
              { value: 'manual', label: 'Chấm tay' },
            ]}
          />
        </div>
      </div>

      {error && <div className="text-sm text-danger mb-2">{error}</div>}

      <Table
        rowKey="_key"
        columns={[
          { key: 'employee', label: 'Nhân viên', render: (r) => <span className="font-semibold">{r.employee.full_name}</span> },
          { key: 'department', label: 'Phòng ban', render: (r) => r.employee.department || '—' },
          { key: 'shift', label: 'Ca', render: (r) => r.shift?.name || '—' },
          { key: 'check_in_time', label: 'Giờ vào', render: (r) => (r.check_in_time ? r.check_in_time.slice(11, 16) : '—') },
          { key: 'check_out_time', label: 'Giờ ra', render: (r) => (r.check_out_time ? r.check_out_time.slice(11, 16) : '—') },
          { key: 'status', label: 'Trạng thái', render: (r) => <Badge tone={(STATUS_BADGE[r.status] || STATUS_BADGE.incomplete).tone}>{(STATUS_BADGE[r.status] || STATUS_BADGE.incomplete).label}</Badge> },
          { key: 'type', label: 'Loại', render: (r) => (r.type === 'remote' ? '📍 Remote' : r.type ? 'Onsite' : '—') },
        ]}
        rows={rows.map((r) => ({ ...r, _key: r.id || r.employee.id }))}
      />

      <Modal
        open={open}
        title="Tạo chấm công thủ công"
        onClose={() => setOpen(false)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setOpen(false)}>Huỷ</Button>
            <Button variant="primary" onClick={submit}>Lưu</Button>
          </>
        }
      >
        <div className="grid grid-cols-2 gap-3.5 min-w-[420px]">
          <Select label="Nhân viên" value={form.employee_id} onChange={(e) => setForm({ ...form, employee_id: e.target.value })} options={[{ value: '', label: '—' }, ...employees.map((e) => ({ value: e.id, label: e.full_name }))]} />
          <Select label="Ca làm" value={form.shift_id} onChange={(e) => setForm({ ...form, shift_id: e.target.value })} options={[{ value: '', label: '—' }, ...shifts.map((s) => ({ value: s.id, label: s.name }))]} />
          <label className="flex flex-col gap-1.5">
            <span className="text-[12.5px] font-semibold text-ink-400">Ngày</span>
            <input type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} className="px-3 py-2.5 rounded-lg border border-line text-[13.5px]" />
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-[12.5px] font-semibold text-ink-400">Giờ vào</span>
            <input type="datetime-local" value={form.check_in_time} onChange={(e) => setForm({ ...form, check_in_time: e.target.value })} className="px-3 py-2.5 rounded-lg border border-line text-[13.5px]" />
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-[12.5px] font-semibold text-ink-400">Giờ ra</span>
            <input type="datetime-local" value={form.check_out_time} onChange={(e) => setForm({ ...form, check_out_time: e.target.value })} className="px-3 py-2.5 rounded-lg border border-line text-[13.5px]" />
          </label>
          <Input label="Ghi chú" value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} />
        </div>
        {saveError && <div className="text-[13px] text-danger mt-3">{saveError}</div>}
      </Modal>
    </div>
  );
}

export default AttendanceDaily;
```

- [ ] **Step 6: Run test to verify it passes**

Run: `cd frontend && npm run test -- AttendanceDaily`
Expected: 2 passed

- [ ] **Step 7: Add the route — modify `frontend/src/router.jsx`**

```jsx
import AttendanceDaily from './pages/AttendanceDaily';
// ...
{ path: '/attendance', element: <AttendanceDaily /> },
```

- [ ] **Step 8: Run full frontend suite to verify no regressions**

Run: `cd frontend && npm run test`
Expected: all passing

- [ ] **Step 9: Commit**

```bash
git add frontend/src/api/attendance.js frontend/src/hooks/useAttendanceDaily.js frontend/src/pages/AttendanceDaily.jsx frontend/src/pages/AttendanceDaily.test.jsx frontend/src/router.jsx
git commit -m "feat: add Attendance Daily page (filtered log + manual entry)"
```

---

# Task 12: Devices page

Only "Device List" and "Device Logs" sub-tabs (per Global Constraints — no Health/Sync Center/Firmware/License, no backend endpoint exists). Consumes `GET/POST /api/devices` (`DeviceOut`: `{id,name,serial_number,ip_address,port,office,last_online_at,status,firmware_version}` — **no `type` field**, unlike the design handoff's mock data; `status` is the string `"online"`/`"offline"`, already computed server-side), `POST /{id}/ping` (DIRECTOR/HR, 503 if unreachable), `POST /{id}/sync-time`, `POST /{id}/sync-users`, `GET /{id}/events` (`DeviceEventOut`: `{id,device_user_id,employee_name,event_type,event_time,verify_mode,processed}` — **per-device**, unlike the handoff's flat cross-device mock log, so "Device Logs" needs a device picker). `POST /api/devices` (create) is **DIRECTOR-only** (`require_role("DIRECTOR")`, not HR) — the "+ Thêm thiết bị" button is hidden for HR.

**Files:**
- Create: `frontend/src/api/devices.js`
- Create: `frontend/src/hooks/useDevices.js`
- Create: `frontend/src/pages/Devices.jsx`
- Modify: `frontend/src/router.jsx` (add `/devices`)
- Test: `frontend/src/pages/Devices.test.jsx`

**Interfaces:**
- Produces: `getDevices`, `createDevice`, `pingDevice`, `syncDeviceTime`, `syncDeviceUsers`, `getDeviceEvents(id, params)` in `api/devices.js`. `useDevices() -> {devices, loading, error, refetch}`.
- Consumes: `useOffices` (Task 8) for the create-device form's office select.

- [ ] **Step 1: Write the failing test — create `frontend/src/pages/Devices.test.jsx`**

```jsx
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Devices from './Devices';
import { useAuthStore } from '../store/authStore';

vi.mock('../api/devices', () => ({
  getDevices: vi.fn(),
  createDevice: vi.fn(),
  pingDevice: vi.fn(),
  syncDeviceTime: vi.fn(),
  syncDeviceUsers: vi.fn(),
  getDeviceEvents: vi.fn(),
}));
vi.mock('../api/offices', () => ({ getOffices: vi.fn() }));

import { getDevices, pingDevice, getDeviceEvents } from '../api/devices';
import { getOffices } from '../api/offices';

describe('Devices', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useAuthStore.setState({ user: { id: '1', full_name: 'Director A', role: 'DIRECTOR' }, accessToken: 'tok' });
    getOffices.mockResolvedValue([]);
    getDevices.mockResolvedValue([
      { id: 'dev1', name: 'May cong 1', serial_number: 'SN001', ip_address: '192.168.1.10', port: 4370, office: null, last_online_at: null, status: 'online', firmware_version: '1.0' },
    ]);
  });

  it('renders the device list and pings a device', async () => {
    pingDevice.mockResolvedValue({ reachable: true, latency_ms: 12 });
    render(<Devices />);
    expect(await screen.findByText('May cong 1')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Ping' }));
    expect(await screen.findByText('Phản hồi sau 12ms')).toBeInTheDocument();
  });

  it('shows device logs after selecting a device on the Logs tab', async () => {
    getDeviceEvents.mockResolvedValue([
      { id: 'ev1', device_user_id: '007', employee_name: 'Nguyen Van A', event_type: 'checkin', event_time: '2026-07-22T01:10:00+00:00', verify_mode: 'face', processed: true },
    ]);
    render(<Devices />);
    await screen.findByText('May cong 1');

    fireEvent.click(screen.getByText('Device Logs'));
    fireEvent.change(screen.getByLabelText('Chọn thiết bị'), { target: { value: 'dev1' } });

    expect(await screen.findByText('Nguyen Van A')).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm run test -- Devices`
Expected: FAIL — `Cannot find module './Devices'`

- [ ] **Step 3: Create `frontend/src/api/devices.js`**

```js
import { api } from './client';

export async function getDevices() {
  const { data } = await api.get('/api/devices');
  return data.data;
}

export async function createDevice(payload) {
  const { data } = await api.post('/api/devices', payload);
  return data.data;
}

export async function pingDevice(id) {
  const { data } = await api.post(`/api/devices/${id}/ping`);
  return data.data;
}

export async function syncDeviceTime(id) {
  const { data } = await api.post(`/api/devices/${id}/sync-time`);
  return data.data;
}

export async function syncDeviceUsers(id) {
  const { data } = await api.post(`/api/devices/${id}/sync-users`);
  return data.data;
}

export async function getDeviceEvents(id, params) {
  const { data } = await api.get(`/api/devices/${id}/events`, { params });
  return data.data;
}
```

- [ ] **Step 4: Create `frontend/src/hooks/useDevices.js`**

```js
import { useEffect, useState, useCallback } from 'react';
import { getDevices } from '../api/devices';

export function useDevices() {
  const [devices, setDevices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getDevices()
      .then(setDevices)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được thiết bị'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { devices, loading, error, refetch };
}
```

- [ ] **Step 5: Create `frontend/src/pages/Devices.jsx`**

Note: `Toast` (Task 4) is deliberately used here for the ping/sync action results — a transient, auto-dismissing notification is exactly its designed purpose, unlike the persistent inline error text used elsewhere in this plan for list-loading/form-save failures.

```jsx
import { useState, useEffect } from 'react';
import PillTabs from '../components/navigation/PillTabs';
import Select from '../components/forms/Select';
import Input from '../components/forms/Input';
import Button from '../components/forms/Button';
import Badge from '../components/feedback/Badge';
import Modal from '../components/overlays/Modal';
import Toast from '../components/feedback/Toast';
import Table from '../components/data-display/Table';
import DeviceStatusDot from '../components/data-display/DeviceStatusDot';
import { useDevices } from '../hooks/useDevices';
import { useOffices } from '../hooks/useOffices';
import { createDevice, pingDevice, syncDeviceTime, syncDeviceUsers, getDeviceEvents } from '../api/devices';
import { useAuthStore } from '../store/authStore';

const EMPTY_DEVICE = { name: '', serial_number: '', office_id: '', ip_address: '', port: 4370 };

function DeviceListPanel({ devices, offices, refetch, currentRole, setActionMessage }) {
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(EMPTY_DEVICE);
  const [saveError, setSaveError] = useState('');

  async function submit() {
    setSaveError('');
    try {
      await createDevice(form);
      setOpen(false);
      setForm(EMPTY_DEVICE);
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không thêm được thiết bị');
    }
  }

  async function handlePing(id) {
    try {
      const result = await pingDevice(id);
      setActionMessage(result.reachable ? `Phản hồi sau ${result.latency_ms}ms` : 'Thiết bị không phản hồi');
    } catch {
      setActionMessage('Không kết nối được thiết bị');
    }
  }

  async function handleSyncTime(id) {
    await syncDeviceTime(id);
    setActionMessage('Đã xếp lệnh đồng bộ giờ vào hàng đợi');
  }

  async function handleSyncUsers(id) {
    const result = await syncDeviceUsers(id);
    setActionMessage(result.message);
  }

  return (
    <div>
      <div className="flex justify-end mb-3.5">
        {currentRole === 'DIRECTOR' && <Button variant="primary" onClick={() => setOpen(true)}>+ Thêm thiết bị</Button>}
      </div>
      <Table
        rowKey="id"
        columns={[
          { key: 'name', label: 'Tên', render: (d) => <span className="font-semibold">{d.name}</span> },
          { key: 'serial_number', label: 'Serial', render: (d) => <span className="font-mono text-[12.5px]">{d.serial_number}</span> },
          { key: 'ip', label: 'IP:Port', render: (d) => <span className="font-mono text-[12.5px]">{d.ip_address ? `${d.ip_address}:${d.port}` : '—'}</span> },
          { key: 'office', label: 'Cơ sở', render: (d) => d.office?.name || '—' },
          { key: 'status', label: 'Trạng thái', render: (d) => <DeviceStatusDot online={d.status === 'online'} /> },
          {
            key: 'actions',
            label: 'Thao tác',
            render: (d) => (
              <div className="flex gap-1.5">
                <button type="button" onClick={() => handlePing(d.id)} className="px-2.5 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold">Ping</button>
                <button type="button" onClick={() => handleSyncTime(d.id)} className="px-2.5 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold">Sync giờ</button>
                <button type="button" onClick={() => handleSyncUsers(d.id)} className="px-2.5 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold">Sync NV</button>
              </div>
            ),
          },
        ]}
        rows={devices}
      />
      <Modal
        open={open}
        title="Thêm thiết bị"
        onClose={() => setOpen(false)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setOpen(false)}>Huỷ</Button>
            <Button variant="primary" onClick={submit}>Lưu</Button>
          </>
        }
      >
        <div className="grid grid-cols-2 gap-3.5 min-w-[420px]">
          <Input label="Tên thiết bị" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <Input label="Serial number" value={form.serial_number} onChange={(e) => setForm({ ...form, serial_number: e.target.value })} />
          <Select label="Cơ sở" value={form.office_id} onChange={(e) => setForm({ ...form, office_id: e.target.value })} options={[{ value: '', label: '—' }, ...offices.map((o) => ({ value: o.id, label: o.name }))]} />
          <Input label="Địa chỉ IP" value={form.ip_address} onChange={(e) => setForm({ ...form, ip_address: e.target.value })} />
          <Input label="Port" type="number" value={form.port} onChange={(e) => setForm({ ...form, port: Number(e.target.value) })} />
        </div>
        {saveError && <div className="text-[13px] text-danger mt-3">{saveError}</div>}
      </Modal>
    </div>
  );
}

function DeviceLogsPanel({ devices }) {
  const [selectedDeviceId, setSelectedDeviceId] = useState('');
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  function loadEvents(deviceId) {
    setSelectedDeviceId(deviceId);
    if (!deviceId) {
      setEvents([]);
      return;
    }
    setLoading(true);
    setError('');
    getDeviceEvents(deviceId, { page: 1, per_page: 50 })
      .then(setEvents)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được nhật ký'))
      .finally(() => setLoading(false));
  }

  return (
    <div>
      <div className="mb-3.5 max-w-xs">
        <Select
          label="Chọn thiết bị"
          value={selectedDeviceId}
          onChange={(e) => loadEvents(e.target.value)}
          options={[{ value: '', label: '— Chọn thiết bị —' }, ...devices.map((d) => ({ value: d.id, label: d.name }))]}
        />
      </div>
      {loading && <div className="text-sm text-ink-400">Đang tải...</div>}
      {error && <div className="text-sm text-danger">{error}</div>}
      {!loading && selectedDeviceId && (
        <Table
          rowKey="id"
          columns={[
            { key: 'event_time', label: 'Giờ', render: (l) => l.event_time.slice(11, 16) },
            { key: 'device_user_id', label: 'Mã NV', render: (l) => <span className="font-mono text-[12.5px]">{l.device_user_id}</span> },
            { key: 'employee_name', label: 'Nhân viên', render: (l) => l.employee_name || '—' },
            { key: 'event_type', label: 'Sự kiện' },
            { key: 'verify_mode', label: 'Xác thực', render: (l) => l.verify_mode || '—' },
            { key: 'processed', label: 'Xử lý', render: (l) => <Badge tone={l.processed ? 'success' : 'neutral'}>{l.processed ? 'Đã xử lý' : 'Chưa xử lý'}</Badge> },
          ]}
          rows={events}
        />
      )}
    </div>
  );
}

function Devices() {
  const { devices, error, refetch } = useDevices();
  const { offices } = useOffices();
  const currentRole = useAuthStore((s) => s.user?.role);
  const [sub, setSub] = useState('list');
  const [actionMessage, setActionMessage] = useState('');
  const [toastVisible, setToastVisible] = useState(false);
  const offlineCount = devices.filter((d) => d.status !== 'online').length;

  useEffect(() => {
    if (!actionMessage) return undefined;
    setToastVisible(true);
    const timer = setTimeout(() => setToastVisible(false), 3000);
    return () => clearTimeout(timer);
  }, [actionMessage]);

  return (
    <div>
      <div className="flex justify-between items-center mb-4.5">
        <div className="text-[22px] font-extrabold font-display">Thiết bị</div>
        {offlineCount > 0 && <div className="text-[12.5px] text-danger font-semibold">{offlineCount} thiết bị offline</div>}
      </div>
      <div className="mb-5">
        <PillTabs tabs={[{ id: 'list', label: 'Device List' }, { id: 'logs', label: 'Device Logs' }]} activeId={sub} onSelect={setSub} />
      </div>
      {error && <div className="text-sm text-danger mb-2">{error}</div>}
      {sub === 'list' && (
        <DeviceListPanel devices={devices} offices={offices} refetch={refetch} currentRole={currentRole} setActionMessage={setActionMessage} />
      )}
      {sub === 'logs' && <DeviceLogsPanel devices={devices} />}
      <Toast message={actionMessage} visible={toastVisible} />
    </div>
  );
}

export default Devices;
```

- [ ] **Step 6: Run test to verify it passes**

Run: `cd frontend && npm run test -- Devices`
Expected: 2 passed

- [ ] **Step 7: Add the route — modify `frontend/src/router.jsx`**

```jsx
import Devices from './pages/Devices';
// ...
{ path: '/devices', element: <Devices /> },
```

- [ ] **Step 8: Run the full frontend suite one final time**

Run: `cd frontend && npm run test`
Expected: all passing — this is the last task, so this run covers every component, hook, and page built across the whole plan.

- [ ] **Step 9: Commit**

```bash
git add frontend/src/api/devices.js frontend/src/hooks/useDevices.js frontend/src/pages/Devices.jsx frontend/src/pages/Devices.test.jsx frontend/src/router.jsx
git commit -m "feat: add Devices page (list, ping/sync actions, per-device logs)"
```

**M3-FRONTEND ADMIN CONSOLE COMPLETE** once Task 12 passes: Login, Dashboard, Calendar, Attendance Daily, Employees, Organization, and Devices are all built against real M1/M2/M3 backend APIs, sharing one ported design-system component library. Docker/Nginx wiring and the EMPLOYEE self-service view are follow-up specs (see `docs/superpowers/specs/2026-07-22-m3-frontend-admin-console-design.md`, "Ngoài scope").

