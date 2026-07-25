# Design System + Responsive Audit Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bring all 12 frontend pages into alignment with `docs/FUWA Design System/` (tokens, components, mockups) and add responsive support, fixing issues in place as they're found (no separate report-then-fix step).

**Architecture:** Two shared-infrastructure tasks first (Task 1: sidebar becomes a mobile drawer below `lg`; Task 2: `Modal`/`Table` get responsive-safe width/overflow handling), because every page-level task depends on them — a page can't be verified responsive if its modal/table wrapper is structurally broken on narrow screens. Then one task per page (in nav order), each doing a combined design-system + responsive pass: screenshot at 3 viewports, diff against the mockup (4 pages have one) or the design-system tokens/guidelines (the rest), fix in place, re-screenshot, run that page's tests, commit. A final task covers the shared overlay components that depend on `Modal` (`AttendanceDetailModal`, `Toast`).

**Tech Stack:** React 18 + Tailwind CSS (existing default breakpoints only — `sm`=640px, `md`=768px, `lg`=1024px, no custom breakpoints added), Lucide icons, Vitest/Testing Library. Verification uses Chrome browser automation (`mcp__claude-in-chrome__*` tools) — load them via `ToolSearch` with query `"select:mcp__claude-in-chrome__tabs_context_mcp,mcp__claude-in-chrome__navigate,mcp__claude-in-chrome__computer,mcp__claude-in-chrome__read_page,mcp__claude-in-chrome__tabs_create_mcp,mcp__claude-in-chrome__resize_window"` before Task 3's first browser step (Tasks 1-2 are pure code + Vitest, no browser needed).

## Global Constraints

- Breakpoint targets (from spec, `docs/superpowers/specs/2026-07-25-design-system-responsive-audit.md`): pages other than Kiosk must be **fully optimized at ≥768px** (tablet/desktop) and **merely usable, not polished, below 768px** — except `RemoteCheckin.jsx`, which must be **fully optimized down to ~375px** (real mobile usage). `Kiosk.jsx` is **exempt from all responsive work** — design-system token/icon/casing audit only.
- **AMENDMENT (during Task 3, confirmed by direct diagnosis):** `resize_window` is a no-op in this environment — the Chrome window is fixed at a single size (~2048×962) and cannot be resized or emulated to a narrower viewport by any available tool (no CDP device-metrics override, no DevTools device toolbar reachable via automation, no Playwright MCP available). The plan's original 3-viewport screenshot verification (1440×900 / 768×1024 / 375×812) is **not achievable** and is replaced, for every task from Task 3 onward, by: (1) **structural verification** — confirm the exact responsive Tailwind utility classes (`sm:`/`md:`/`lg:` prefixes) are present on the correct elements, either by reading the changed source directly or via `javascript_tool` querying `element.className` in the live page, relying on Tailwind's own compiled `@media` rules to apply correctly at their documented breakpoints (this is a framework guarantee, not something to re-verify per page); (2) **one desktop-scale screenshot** (~2048×962, the fixed window size) per page, used only for the design-system/mockup token/spacing/color/icon visual diff, which doesn't require resizing at all. True pixel-verified multi-viewport rendering is out of reach in this environment — logged as a known gap in `docs/decisions.md`.
- ~~Screenshot verification uses exactly 3 viewport widths (via `resize_window`): 1440×900 (desktop), 768×1024 (tablet), 375×812 (mobile) — skip the 375×812 pass for `Kiosk.jsx` only.~~ Superseded by the amendment above.
- Login for verification: seed data first if the DB is empty (`cd backend && .venv312/Scripts/python.exe -m app.scripts.seed_sample_data`, safe to re-run — it aborts with a message if a department already exists), then log in as `hoangnguyen@fuwa.com.vn` / `Test1234` (DIRECTOR, sees every page) unless a task says otherwise. Dev servers: backend via `docker compose up -d` (port 8000), frontend via `cd frontend && npm run dev` (port 5173, `http://localhost:5173`).
- No new automated tests for responsive layout itself (Vitest/jsdom doesn't render real layout at multiple viewports) — responsive correctness is verified per the AMENDMENT above (structural class check + single desktop screenshot), not by multi-viewport browser screenshot. Every pre-existing automated test must keep passing after each task; only add/change tests where a shared component's props/behavior actually changes (Tasks 1, 2).
- Never widen scope to add features or change API/business logic — style/markup/responsive only.
- Any design-system deviation found during a page's mockup/guideline comparison that isn't already listed in that task (i.e., discovered live, not predicted here) gets fixed the same way as the listed ones (token classes, not new hardcoded values) and gets one line logged in `docs/decisions.md` following this project's existing convention (`[YYYY-MM-DD] [frontend, design-system] Gap: ... → Decision: ...`) if it's non-obvious enough that a future reader would otherwise be confused by the diff — skip the log for trivial one-line fixes (e.g. a single wrong text color class).
- Commit once per task, after that task's tests pass.

---

### Task 1: `AppShell` — mobile nav drawer below `lg`

**Files:**
- Modify: `frontend/src/components/layout/AppShell.jsx`
- Modify: `frontend/src/components/layout/AppShell.test.jsx`

**Interfaces:**
- Consumes: `SidebarNav` (`frontend/src/components/navigation/SidebarNav.jsx`, unchanged props: `items`, `activeId`, `onSelect`, `companyName`, `userLine`).
- Produces: no change to `AppShell`'s own external interface (still a router layout route, no props) — later tasks don't depend on any new export from this file, only on the fact that every page rendered inside it is now reachable via a working mobile nav.

- [ ] **Step 1: Write the failing tests**

Append to `frontend/src/components/layout/AppShell.test.jsx`, inside the existing `describe('AppShell', ...)` block:

```jsx
  it('opens the mobile nav drawer when the hamburger button is clicked, and closes it via the backdrop', () => {
    renderShell();
    expect(screen.queryByTestId('mobile-nav-backdrop')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Mở menu điều hướng' }));
    expect(screen.getByTestId('mobile-nav-backdrop')).toBeInTheDocument();
    fireEvent.click(screen.getByTestId('mobile-nav-backdrop'));
    expect(screen.queryByTestId('mobile-nav-backdrop')).not.toBeInTheDocument();
  });

  it('closes the mobile nav drawer after a nav item inside it is selected', () => {
    renderShell();
    fireEvent.click(screen.getByRole('button', { name: 'Mở menu điều hướng' }));
    const navMatches = screen.getAllByText('Tổng quan');
    fireEvent.click(navMatches[navMatches.length - 1]);
    expect(screen.queryByTestId('mobile-nav-backdrop')).not.toBeInTheDocument();
  });
```

Update the top of the file to import `fireEvent`:

```jsx
import { render, screen, fireEvent } from '@testing-library/react';
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- --run AppShell`
Expected: FAIL — no button with accessible name "Mở menu điều hướng" exists yet.

- [ ] **Step 3: Implement the mobile drawer**

Replace `frontend/src/components/layout/AppShell.jsx` with:

```jsx
import { useState } from 'react';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import { LayoutDashboard, CalendarDays, ClipboardList, Users, Building2, Cpu, FileSpreadsheet, Settings as SettingsIcon, LogOut, Menu } from 'lucide-react';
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
  { id: '/reports', label: 'Báo cáo', icon: FileSpreadsheet },
  { id: '/settings', label: 'Cài đặt', icon: SettingsIcon },
];

function AppShell() {
  const location = useLocation();
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const logoutStore = useAuthStore((s) => s.logout);
  const [drawerOpen, setDrawerOpen] = useState(false);

  async function handleLogout() {
    try {
      await logoutApi();
    } finally {
      logoutStore();
      navigate('/login');
    }
  }

  function handleSelect(id) {
    navigate(id);
    setDrawerOpen(false);
  }

  const userLine = user ? `${user.full_name} · ${user.role}` : '';

  return (
    <div className="flex h-screen bg-surface-app">
      <div className="hidden lg:flex">
        <SidebarNav items={NAV_ITEMS} activeId={location.pathname} onSelect={handleSelect} userLine={userLine} />
      </div>

      {drawerOpen && (
        <div
          data-testid="mobile-nav-backdrop"
          className="fixed inset-0 bg-black/40 z-40 lg:hidden"
          onClick={() => setDrawerOpen(false)}
        />
      )}
      {drawerOpen && (
        <div className="fixed inset-y-0 left-0 z-50 lg:hidden">
          <SidebarNav items={NAV_ITEMS} activeId={location.pathname} onSelect={handleSelect} userLine={userLine} />
        </div>
      )}

      <div className="flex-1 flex flex-col overflow-hidden min-w-0">
        <div className="flex items-center justify-between px-4 py-3 lg:justify-end lg:px-8 lg:py-4 border-b border-line bg-white">
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            aria-label="Mở menu điều hướng"
            className="lg:hidden flex items-center justify-center w-9 h-9 rounded-md text-ink-600 hover:bg-surface-app"
          >
            <Menu size={20} />
          </button>
          <div className="font-bold text-sm font-display lg:hidden">FUWA</div>
          <button type="button" onClick={handleLogout} className="flex items-center gap-1.5 text-[13px] font-semibold text-ink-600 hover:text-danger">
            <LogOut size={16} />
            <span className="hidden sm:inline">Đăng xuất</span>
          </button>
        </div>
        <div className="flex-1 overflow-y-auto px-4 py-5 md:px-6 md:py-6 lg:px-8 lg:py-7 max-w-content">
          <Outlet />
        </div>
      </div>
    </div>
  );
}

export default AppShell;
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npm test -- --run AppShell`
Expected: PASS (3/3 — 1 pre-existing + 2 new).

- [ ] **Step 5: Run the full frontend suite**

Run: `cd frontend && npm test -- --run`
Expected: all tests PASS, no regressions.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/components/layout/AppShell.jsx frontend/src/components/layout/AppShell.test.jsx
git commit -m "feat: add mobile nav drawer to AppShell for responsive support"
```

---

### Task 2: `Modal` + `Table` — responsive-safe width/overflow

**Files:**
- Modify: `frontend/src/components/overlays/Modal.jsx`
- Modify: `frontend/src/components/data-display/Table.jsx`
- Modify: `frontend/src/components/data-display/Table.test.jsx`
- Verify unchanged: `frontend/src/components/overlays/Modal.test.jsx` (no edits — must keep passing as-is)

**Interfaces:**
- `Modal`'s props (`open/title/children/onClose/footer`) are unchanged — only internal className/structure changes, so every existing caller across the app is unaffected.
- `Table`'s props (`columns/rows/rowKey/onRowClick`) are unchanged — the row `className` still contains `"grid"` so `Table.test.jsx`'s existing `closest('[class*="grid"]')` selector keeps working.

**Why this is a prerequisite for every page task:** `Modal.jsx` currently has `min-w-[420px]` with no `max-w`/`max-h` — on a 375px-wide screen this guarantees horizontal overflow of every modal in the app (edit-employee, add-device, profile, etc.). `Table.jsx`'s outer container is `overflow-hidden` (clips content) instead of `overflow-x-auto` (scrolls it) — the opposite of what the design system's own layout guideline says ("tables scroll inside rounded containers... rather than breaking the frame").

- [ ] **Step 1: Write the failing test for `Table`'s scroll wrapper**

Append to `frontend/src/components/data-display/Table.test.jsx`, inside the existing `describe` block:

```jsx
  it('wraps rows in a horizontally scrollable container so wide tables do not break their frame on narrow screens', () => {
    render(<Table columns={columns} rows={rows} rowKey="id" />);
    expect(screen.getByTestId('table-scroll')).toHaveClass('overflow-x-auto');
  });
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- --run data-display/Table`
Expected: FAIL — no element with `data-testid="table-scroll"` exists yet.

- [ ] **Step 3: Implement the `Table` scroll wrapper**

Replace `frontend/src/components/data-display/Table.jsx` with:

```jsx
function Table({ columns, rows, rowKey, onRowClick }) {
  const gridTemplateColumns = columns.map((c) => c.width || 'minmax(140px, 1fr)').join(' ');
  return (
    <div className="bg-white border border-line rounded-xl overflow-hidden font-body">
      <div data-testid="table-scroll" className="overflow-x-auto">
        <div style={{ minWidth: 'max-content' }}>
          <div className="grid px-5 py-3 text-xs font-bold text-ink-400 tracking-wide border-b border-surface-sunken" style={{ gridTemplateColumns }}>
            {columns.map((c) => (
              <div key={c.key}>{c.label}</div>
            ))}
          </div>
          {rows.map((row, i) => (
            <div
              key={rowKey ? row[rowKey] : i}
              onClick={onRowClick ? () => onRowClick(row) : undefined}
              className={[
                'grid px-5 py-3 text-[13.5px] items-center hover:bg-surface-app transition-colors duration-150',
                onRowClick && 'cursor-pointer',
                i < rows.length - 1 && 'border-b border-surface-sunken',
              ].filter(Boolean).join(' ')}
              style={{ gridTemplateColumns }}
            >
              {columns.map((c) => (
                <div key={c.key}>{c.render ? c.render(row) : row[c.key]}</div>
              ))}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export default Table;
```

(`minmax(140px, 1fr)` replaces the old bare `'1fr'` default so columns without an explicit `width` have a real minimum — without it, `1fr` tracks shrink to 0 and the grid never actually overflows, so `overflow-x-auto` would never trigger and text would just squash illegibly instead.)

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- --run data-display/Table`
Expected: PASS (3/3 — 2 pre-existing + 1 new).

- [ ] **Step 5: Implement the `Modal` width/height cap**

Replace `frontend/src/components/overlays/Modal.jsx` with:

```jsx
function Modal({ open, title, children, onClose, footer }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 bg-[rgba(26,34,38,0.35)] flex items-center justify-center z-50 p-4" onClick={onClose}>
      <div className="bg-white rounded-2xl p-6 w-full max-w-[420px] max-h-[90vh] overflow-y-auto shadow-lg font-body" onClick={(e) => e.stopPropagation()}>
        {title && <div className="text-[15.5px] font-bold font-display mb-4">{title}</div>}
        {children}
        {footer && <div className="flex justify-end gap-2.5 mt-5">{footer}</div>}
      </div>
    </div>
  );
}

export default Modal;
```

(`min-w-[420px]` → `w-full max-w-[420px]`: the modal now shrinks to fit narrow viewports instead of forcing a fixed 420px, capped at 420px on wide screens same as before. `p-4` on the backdrop keeps the modal off the screen edges on mobile. `max-h-[90vh] overflow-y-auto` lets tall content — like the map inside `AttendanceDetailModal`, Task 14 — scroll internally instead of getting clipped or pushing off-screen.)

**Note for later tasks:** several pages have their own `min-w-[420px]` div directly inside a `Modal` (found via `grep -n "min-w-\[420px\]" frontend/src/pages/*.jsx`: `Employees.jsx:300,365,435`, `Devices.jsx:114`, `AttendanceDaily.jsx:158`). Now that `Modal` itself caps at `max-w-[420px]`, those inner `min-w-[420px]` divs would force the modal wider than its own cap again on narrow screens — each page task below removes its own occurrence (usually just deleting `min-w-[420px]` from the className, since the content already fits at 420px and `Modal`'s new `w-full` makes it fill whatever width is available).

- [ ] **Step 6: Run `Modal.test.jsx` to verify no regressions**

Run: `cd frontend && npm test -- --run overlays/Modal`
Expected: PASS (2/2), same assertions as before, no test file changes needed.

- [ ] **Step 7: Run the full frontend suite**

Run: `cd frontend && npm test -- --run`
Expected: all tests PASS, no regressions.

- [ ] **Step 8: Commit**

```bash
git add frontend/src/components/overlays/Modal.jsx frontend/src/components/data-display/Table.jsx frontend/src/components/data-display/Table.test.jsx
git commit -m "fix: make Modal and Table responsive-safe (width cap + horizontal scroll)"
```

---

### Task 3: `Login.jsx`

**Files:**
- Modify: `frontend/src/pages/Login.jsx`
- Verify unchanged: `frontend/src/pages/Login.test.jsx`

No mockup for this page (not in `ui_kits/attendance/`) — audit against tokens/guidelines directly. Pre-scan (`grep -nP "[\x{1F300}-\x{1FAFF}\x{2600}-\x{27BF}]|#[0-9A-Fa-f]{3,8}\b" frontend/src/pages/Login.jsx`) found no emoji and no hardcoded colors — this page already uses tokens correctly. It's also already close to responsive-safe (`w-full max-w-sm` form, no fixed pixel widths) — the one real gap is the outer wrapper has no horizontal padding, so on a viewport narrower than the form's natural width the form can touch the screen edges.

- [ ] **Step 1: Fix the outer wrapper padding**

In `frontend/src/pages/Login.jsx`, change:

```jsx
    <div className="min-h-screen bg-surface-app flex items-center justify-center">
```

to:

```jsx
    <div className="min-h-screen bg-surface-app flex items-center justify-center px-4">
```

- [ ] **Step 2: Start the dev environment**

Run: `docker compose up -d` (backend, postgres, redis), then `cd backend && .venv312/Scripts/python.exe -m app.scripts.seed_sample_data` (skips if already seeded), then in a second terminal `cd frontend && npm run dev`.

- [ ] **Step 3: Screenshot at 3 viewports**

Load `ToolSearch` with `"select:mcp__claude-in-chrome__tabs_context_mcp,mcp__claude-in-chrome__navigate,mcp__claude-in-chrome__computer,mcp__claude-in-chrome__read_page,mcp__claude-in-chrome__tabs_create_mcp,mcp__claude-in-chrome__resize_window"`. Open a new tab, navigate to `http://localhost:5173/login`. Resize to 1440×900, screenshot; resize to 768×1024, screenshot; resize to 375×812, screenshot. Confirm the form stays centered, fully visible, and doesn't touch the screen edges at 375px.

- [ ] **Step 4: Run the page's test**

Run: `cd frontend && npm test -- --run Login`
Expected: PASS, unchanged (the padding change doesn't affect any existing assertion).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/pages/Login.jsx
git commit -m "fix: add horizontal padding to Login page so the form never touches the screen edge on mobile"
```

---

### Task 4: `Dashboard.jsx`

**Files:**
- Modify: `frontend/src/pages/Dashboard.jsx`
- Verify unchanged: `frontend/src/pages/Dashboard.test.jsx`

Has a mockup: `docs/FUWA Design System/ui_kits/attendance/Dashboard.jsx`. Two known issues found by pre-scan:
1. Line 26 uses the Unicode warning-sign glyph `⚠` as an icon inside the late-no-checkin banner — the design system explicitly bans emoji/glyph icons in favor of Lucide (`readme.md`: "no emoji are used as functional icons").
2. Three grids are hardcoded to a fixed column count with no responsive variant (KPI cards line 30, two-column layout line 37, shifts grid line 83) — on tablet/mobile these would squeeze 3-4 columns into a narrow viewport.

- [ ] **Step 1: Replace the emoji with a Lucide icon and make the 3 grids responsive**

In `frontend/src/pages/Dashboard.jsx`, add to the imports:

```jsx
import { AlertTriangle } from 'lucide-react';
```

Replace the banner block (lines 24-28):

```jsx
      {data.stats.late_no_checkin > 0 && (
        <div className="bg-warning-tint text-[#8A6D1A] rounded-xl px-4 py-3 mb-6 text-[13.5px] font-semibold flex items-center gap-2">
          <AlertTriangle size={16} className="shrink-0" />
          {data.stats.late_no_checkin} nhân viên chưa chấm công quá 30 phút vào ca
        </div>
      )}
```

Change line 30 (KPI grid):

```jsx
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
```

Change line 37 (two-column layout):

```jsx
      <div className="grid grid-cols-1 lg:grid-cols-[1.4fr_1fr] gap-4 mb-4 items-start">
```

Change line 83 (shifts grid):

```jsx
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
```

- [ ] **Step 2: Run the page's test**

Run: `cd frontend && npm test -- --run Dashboard`
Expected: PASS unchanged — the existing regex assertion `/3 nhân viên chưa chấm công quá 30 phút vào ca/` matches the text node regardless of the icon now sitting next to it (verified: the mocked test's `getByText` uses a substring/regex match against the text content, not an exact-string match against the whole banner).

- [ ] **Step 3: Screenshot at 3 viewports and diff against the mockup**

Ensure dev servers are running (Task 3, Step 2). Navigate to `http://localhost:5173/dashboard`, log in first if the session isn't active. Screenshot at 1440×900, 768×1024, 375×812. Open `docs/FUWA Design System/ui_kits/attendance/Dashboard.jsx` and compare structure/spacing/color against the 1440px screenshot (this is the "desktop" comparison point — the mockup itself has no responsive variants, it's the visual/token source of truth, not a breakpoint reference). Confirm at 768px the KPI cards are 2-per-row and the two main cards stack sensibly (not overlapping/clipped); at 375px everything is single-column and readable.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/pages/Dashboard.jsx
git commit -m "style: replace emoji warning icon with Lucide AlertTriangle, make Dashboard grids responsive"
```

---

### Task 5: `Calendar.jsx`

**Files:**
- Modify: `frontend/src/pages/Calendar.jsx`
- Verify unchanged: `frontend/src/pages/Calendar.test.jsx`

No mockup. Pre-scan found no emoji/hardcoded colors. One known gap: the filter bar grid (line 88, `grid-cols-3`) has no responsive variant.

- [ ] **Step 1: Make the filter grid responsive**

In `frontend/src/pages/Calendar.jsx`, change line 88:

```jsx
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
```

- [ ] **Step 2: Run the page's test**

Run: `cd frontend && npm test -- --run Calendar`
Expected: PASS unchanged.

- [ ] **Step 3: Screenshot at 3 viewports and audit against tokens/guidelines**

Navigate to `http://localhost:5173/calendar`. Screenshot at 1440×900, 768×1024, 375×812. Pay particular attention to the month grid (7-day calendar layout) — confirm it doesn't force horizontal overflow at 768px/375px (a calendar grid is inherently the hardest layout on this page to shrink; if it truly can't fit at 375px, horizontal scroll on its container is an acceptable "usable, not polished" outcome per the Global Constraints — do not attempt to redesign the grid into a list view, that's out of scope). Compare colors/typography/spacing against `docs/FUWA Design System/tokens/` and `guidelines/colors-*.html`, `guidelines/type-*.html`. Fix anything found per the Global Constraints' logging rule.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/pages/Calendar.jsx
git commit -m "style: make Calendar filter bar responsive"
```

---

### Task 6: `AttendanceDaily.jsx`

**Files:**
- Modify: `frontend/src/pages/AttendanceDaily.jsx`
- Verify unchanged: `frontend/src/pages/AttendanceDaily.test.jsx`

No mockup. Two known gaps: filter grid (line 107, `grid-cols-4`) has no responsive variant; the manual-entry modal content (line 158) has `min-w-[420px]`, which — now that `Modal` itself caps at `max-w-[420px]` (Task 2) — would force the modal wider than its own cap on narrow screens.

- [ ] **Step 1: Make the filter grid responsive and remove the redundant modal `min-w`**

In `frontend/src/pages/AttendanceDaily.jsx`, change line 107:

```jsx
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
```

Change line 158:

```jsx
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
```

- [ ] **Step 2: Run the page's test**

Run: `cd frontend && npm test -- --run AttendanceDaily`
Expected: PASS unchanged.

- [ ] **Step 3: Screenshot at 3 viewports and audit**

Navigate to `http://localhost:5173/attendance`. Screenshot at 1440×900, 768×1024, 375×812; open the manual-entry modal (button in the page header) and screenshot it too at all 3 widths — confirm it no longer overflows at 375px. Audit colors/casing/spacing against the design system tokens/guidelines (no mockup exists for this page). Fix anything found per the Global Constraints' logging rule.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/pages/AttendanceDaily.jsx
git commit -m "style: make AttendanceDaily filter bar and manual-entry modal responsive"
```

---

### Task 7: `Employees.jsx`

**Files:**
- Modify: `frontend/src/pages/Employees.jsx`
- Verify unchanged: `frontend/src/pages/Employees.test.jsx`

Has a mockup: `docs/FUWA Design System/ui_kits/attendance/Employees.jsx`. Known gaps: filter grid (line 223, `grid-cols-3`); 3 separate `min-w-[420px]` divs inside modals (lines 300, 365, 435 — same redundant-cap issue as Task 6, now that `Modal` caps width itself); the profile modal's stats grid (line 400, `grid-cols-3`) doesn't need a breakpoint change itself (it's inside a modal capped at 420px either way) but loses its now-removed parent `min-w-[420px]`, so verify it still reads fine at that width.

- [ ] **Step 1: Make the filter grid responsive and remove the 3 redundant modal `min-w`s**

In `frontend/src/pages/Employees.jsx`, change line 223:

```jsx
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
```

Change line 300:

```jsx
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
```

Change line 365:

```jsx
          <div>
```

Change line 435:

```jsx
          <div>
```

- [ ] **Step 2: Run the page's test**

Run: `cd frontend && npm test -- --run Employees`
Expected: PASS unchanged.

- [ ] **Step 3: Screenshot at 3 viewports and diff against the mockup**

Navigate to `http://localhost:5173/employees`. Screenshot the list view at 1440×900, 768×1024, 375×812. Open the add/edit modal, the profile modal (click an employee name), and the import-result modal, screenshotting each at all 3 widths. Compare the list view against `docs/FUWA Design System/ui_kits/attendance/Employees.jsx` at 1440px. Confirm the profile modal's calendar-strip (`flex gap-1 flex-wrap`, line 378) still wraps sensibly without its old `min-w-[420px]` parent.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/pages/Employees.jsx
git commit -m "style: align Employees page with design system mockup, make filter bar and modals responsive"
```

---

### Task 8: `Organization.jsx` + `ShiftsPanel.jsx` + `OfficesPanel.jsx` + `DepartmentsPanel.jsx`

**Files:**
- Modify: `frontend/src/pages/organization/ShiftsPanel.jsx`
- Modify: `frontend/src/pages/organization/OfficesPanel.jsx`
- Verify unchanged: `frontend/src/pages/Organization.jsx`, `frontend/src/pages/organization/DepartmentsPanel.jsx` (pre-scan found no grid/hardcoded-color issues in either)
- Verify unchanged: `frontend/src/pages/organization/ShiftsPanel.test.jsx`

No mockup for this page. Known gaps: `ShiftsPanel.jsx:70` and `OfficesPanel.jsx:54` both use `grid-cols-2` with no responsive variant (both are form grids inside a `Modal`, same class of fix as Task 6/7).

- [ ] **Step 1: Make both form grids responsive**

In `frontend/src/pages/organization/ShiftsPanel.jsx`, change line 70:

```jsx
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-3.5">
```

In `frontend/src/pages/organization/OfficesPanel.jsx`, change line 54:

```jsx
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-3.5">
```

- [ ] **Step 2: Run the affected tests**

Run: `cd frontend && npm test -- --run ShiftsPanel`
Expected: PASS unchanged.
Run: `cd frontend && npm test -- --run Organization`
Expected: PASS unchanged (covers `Organization.jsx` and, if present, `OfficesPanel`/`DepartmentsPanel` tests — confirm with `ls frontend/src/pages/organization/*.test.jsx` first which test files actually exist).

- [ ] **Step 3: Screenshot all 3 tabs at 3 viewports and audit**

Navigate to `http://localhost:5173/organization`. Screenshot each of the 3 tabs (Ca làm / Phòng ban / Cơ sở, switched via `PillTabs`) at 1440×900, 768×1024, 375×812. Confirm `PillTabs` itself doesn't overflow or wrap awkwardly at 375px — if the 3 tab labels don't fit on one line at 375px, horizontal scroll on the tab strip is acceptable (same "usable, not polished" allowance as Task 5's calendar grid). Open each panel's add/edit modal and screenshot at all 3 widths. Audit colors/casing against design-system tokens/guidelines. Fix anything found per the Global Constraints' logging rule.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/pages/organization/ShiftsPanel.jsx frontend/src/pages/organization/OfficesPanel.jsx
git commit -m "style: make Organization panel form grids (Shifts, Offices) responsive"
```

---

### Task 9: `Devices.jsx`

**Files:**
- Modify: `frontend/src/pages/Devices.jsx`
- Verify unchanged: `frontend/src/pages/Devices.test.jsx`

Has a mockup: `docs/FUWA Design System/ui_kits/attendance/Devices.jsx`. Known gaps: add-device modal grid (line 114, `grid-cols-2 min-w-[420px]`) and the kiosk-setup-result modal content (line 127, `min-w-[420px]`) both have the redundant-cap issue from Task 2.

- [ ] **Step 1: Fix both modals**

In `frontend/src/pages/Devices.jsx`, change line 114:

```jsx
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
```

Change line 127:

```jsx
          <div className="flex flex-col gap-2">
```

- [ ] **Step 2: Run the page's test**

Run: `cd frontend && npm test -- --run Devices`
Expected: PASS unchanged.

- [ ] **Step 3: Screenshot at 3 viewports and diff against the mockup**

Navigate to `http://localhost:5173/devices`. Screenshot the list at 1440×900, 768×1024, 375×812; open the add-device modal and the kiosk-setup-result modal (note: the kiosk result shows a URL via `font-mono break-all`, line 129 — confirm long URLs actually wrap instead of overflowing at 375px, `break-all` should already handle this but verify visually) at all 3 widths. Compare the list view against `docs/FUWA Design System/ui_kits/attendance/Devices.jsx` at 1440px, including the online/offline `DeviceStatusDot` styling.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/pages/Devices.jsx
git commit -m "style: align Devices page with design system mockup, make modals responsive"
```

---

### Task 10: `Reports.jsx`

**Files:**
- Modify: `frontend/src/pages/Reports.jsx`
- Verify unchanged: `frontend/src/pages/Reports.test.jsx`

No mockup. Known gaps: filter grid (line 147, `grid-cols-2`) and department-summary card grid (line 161, `grid-cols-3`) have no responsive variant. **Not a gap, verify only:** lines 194-209 use hardcoded hex colors (`#43A047`, `#FBC02D`, `#E53935`, `#1A2226`, `#2E7D32`) on Recharts `<Bar>`/`<Line>`/`<LabelList>` `fill`/`stroke` props — Recharts renders raw SVG and cannot consume Tailwind classes, so a literal color value is required there; these five values are exact matches for the `success`/`warning`/`danger`/`ink-900`/`primary` design tokens (`frontend/tailwind.config.js`), so this is correct as-is, not a violation — do not "fix" it into a Tailwind class (would break the chart). The page's 3 table-like containers (lines 186, 202, 213) already have `overflow-x-auto` — also verify only, no fix needed.

- [ ] **Step 1: Make the 2 grids responsive**

In `frontend/src/pages/Reports.jsx`, change line 147:

```jsx
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
```

Change line 161:

```jsx
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
```

- [ ] **Step 2: Run the page's test**

Run: `cd frontend && npm test -- --run Reports`
Expected: PASS unchanged.

- [ ] **Step 3: Screenshot at 3 viewports and audit**

Navigate to `http://localhost:5173/reports`. Screenshot each of the "Tổng hợp" / "Theo phòng ban" / "Biểu đồ" tabs at 1440×900, 768×1024, 375×812. Confirm the Recharts `BarChart`/`LineChart` (trend tab) actually shrink to fit at 768px/375px rather than overflowing — they should already be wrapped in Recharts' `ResponsiveContainer` (verify by reading the component around the chart JSX; if it's missing, that's a real bug to fix, not covered by a pre-written step here since it wasn't found during the pre-scan). Audit colors/casing against design-system guidelines for anything outside the chart itself.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/pages/Reports.jsx
git commit -m "style: make Reports filter bar and department summary grid responsive"
```

---

### Task 11: `Settings.jsx`

**Files:**
- Modify: `frontend/src/pages/Settings.jsx`
- Verify unchanged: `frontend/src/pages/Settings.test.jsx`

No mockup. Known gap: form grid (line 106, `grid-cols-2`) has no responsive variant.

- [ ] **Step 1: Make the form grid responsive**

In `frontend/src/pages/Settings.jsx`, change line 106:

```jsx
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5 mb-3.5">
```

- [ ] **Step 2: Run the page's test**

Run: `cd frontend && npm test -- --run Settings`
Expected: PASS unchanged.

- [ ] **Step 3: Screenshot at 3 viewports and audit**

Navigate to `http://localhost:5173/settings`. Screenshot at 1440×900, 768×1024, 375×812, including the logo-upload control. Audit colors/casing/spacing against design-system tokens/guidelines. Fix anything found per the Global Constraints' logging rule.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/pages/Settings.jsx
git commit -m "style: make Settings form grid responsive"
```

---

### Task 12: `Kiosk.jsx` — design-system audit only, no responsive work

**Files:**
- Modify: `frontend/src/pages/Kiosk.jsx` (only if a design-system deviation is found — pre-scan found none)
- Verify unchanged: `frontend/src/pages/Kiosk.test.jsx`

Has a mockup: `docs/FUWA Design System/ui_kits/attendance/Kiosk.jsx`. Per the Global Constraints, this page is **exempt from responsive work** (fixed touch-screen deployment) — **do not resize the viewport or add any `sm:`/`md:`/`lg:` classes here.** Pre-scan found no emoji or hardcoded colors in `Kiosk.jsx` already. This task is a pure visual/token diff against the mockup at a single desktop-equivalent width.

- [ ] **Step 1: Screenshot at one viewport and diff against the mockup**

Navigate to `http://localhost:5173/kiosk` (no login required — this route uses `kiosk_token`, not JWT; if the kiosk isn't yet paired, follow the pairing flow from `docs/superpowers/plans/2026-07-23-m4-kiosk.md` first, or reuse an already-paired session if one exists from prior manual testing — check for `kiosk-home.png`/`kiosk-checkin-result.png` already in the repo root, which suggest a paired session was screenshotted before this plan existed). Resize to 1440×900 only. Screenshot the idle/home screen and the post-check-in result screen. Compare against `docs/FUWA Design System/ui_kits/attendance/Kiosk.jsx` and the existing `kiosk-home.png`/`kiosk-checkin-result.png` files in the repo root (delete those two files once this task's own fresh screenshots supersede them, since they were ad-hoc artifacts from before this plan, not part of the deliverable).

- [ ] **Step 2: Fix anything found, or confirm none**

If the diff surfaces a real design-system deviation (wrong token color, non-Lucide icon, casing violation), fix it directly in `frontend/src/pages/Kiosk.jsx` and re-screenshot to confirm. If nothing is found, no code change is needed for this task — proceed to Step 3.

- [ ] **Step 3: Run the page's test (only if Step 2 changed code)**

Run: `cd frontend && npm test -- --run Kiosk`
Expected: PASS unchanged.

- [ ] **Step 4: Commit (only if Step 2 changed code, or to remove the superseded screenshots)**

```bash
git add frontend/src/pages/Kiosk.jsx kiosk-home.png kiosk-checkin-result.png
git commit -m "chore: remove superseded ad-hoc kiosk screenshots (design-system audit pass)"
```

(Adjust the message to `"style: align Kiosk screen with design system mockup"` if Step 2 also changed `Kiosk.jsx`.)

---

### Task 13: `RemoteCheckin.jsx` — full mobile optimization

**Files:**
- Modify: `frontend/src/pages/RemoteCheckin.jsx` (only if the live mobile check in Step 2 finds a real issue — pre-scan of the code found none)
- Verify unchanged: `frontend/src/pages/RemoteCheckin.test.jsx`

No mockup. Per the Global Constraints, this is the one non-Kiosk page that must be **fully optimized for real mobile use**, not just "usable." Pre-scan already shows this page was built mobile-first: outer wrapper has `px-5`, card is `w-full max-w-sm`, no fixed pixel widths anywhere, and it already uses the shared `Button` component (`size="lg"`) rather than a raw `<button>`. This task is primarily a **live verification** pass, not a predicted-fix pass — confirm the following actually hold on a real 375px viewport rather than assuming from the code read:

- [ ] **Step 1: Verify `Button size="lg"` meets the ≥44px touch-target guidance**

Read `frontend/src/components/forms/Button.jsx` and check the `lg` size's padding/height computes to at least 44px total (per the spec's mobile checklist item "nút bấm đủ lớn cảm ứng ~44px"). If it doesn't, adjust the `lg` size's Tailwind classes in `Button.jsx` to reach ≥44px — this is a shared component, so re-run the full frontend suite (Step 4) if changed, not just `RemoteCheckin`'s.

- [ ] **Step 2: Screenshot the 3 states at 375×812 (and 768×1024, 1440×900 for completeness)**

Navigate to `http://localhost:5173/remote-checkin`. Screenshot the idle state at all 3 widths. Trigger the check-in button (grant/mock geolocation permission in Chrome first — `mcp__claude-in-chrome__javascript_tool` can call `navigator.geolocation` overrides if the browser's native permission prompt blocks automation; if it can't be automated cleanly, do this step manually and note it rather than skipping verification entirely) and screenshot the resulting "done" state (office name, check-in/check-out time, distance) at 375×812 specifically — confirm none of that text is clipped or overflows horizontally. Also screenshot the error state (deny geolocation) at 375×812.

- [ ] **Step 3: Fix anything found, or confirm none**

If any state overflows or a touch target is too small at 375px, fix it directly in `RemoteCheckin.jsx` (or `Button.jsx` per Step 1) and re-screenshot to confirm.

- [ ] **Step 4: Run tests**

Run: `cd frontend && npm test -- --run RemoteCheckin`
Expected: PASS unchanged.
If `Button.jsx` was touched in Step 1: also run `cd frontend && npm test -- --run` (full suite, since `Button` is used everywhere).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/pages/RemoteCheckin.jsx frontend/src/components/forms/Button.jsx
git commit -m "style: verify and harden RemoteCheckin for real mobile use"
```

(Only `git add` the files actually changed — if Steps 1-3 found nothing to fix, skip this commit entirely, per the "commit once per task" constraint not applying when a task makes no code changes.)

---

### Task 14: Final shared-overlay pass — `AttendanceDetailModal.jsx` + `Toast.jsx`

**Files:**
- Modify: `frontend/src/components/AttendanceDetailModal.jsx` (only if Step 1 finds an issue)
- Modify: `frontend/src/components/feedback/Toast.jsx` (only if Step 2 finds an issue)
- Verify unchanged: `frontend/src/components/AttendanceDetailModal.test.jsx`, `frontend/src/components/feedback/Toast.test.jsx`

Both wrap or float alongside `Modal`, so they inherit Task 2's width/height fix automatically — this task is verification, done last (after every page that opens `AttendanceDetailModal` — Calendar, AttendanceDaily — has already been individually screenshotted in Tasks 5-6) plus a dedicated `Toast` check, since `Toast` isn't triggered from any single page task above.

- [ ] **Step 1: Verify `AttendanceDetailModal` (with its Leaflet map) on a narrow viewport**

Navigate to `http://localhost:5173/calendar`, resize to 375×812, click a real attendance cell to open the detail modal, screenshot it. If the record is a remote check-in with a map, confirm the ~220px-tall `MapContainer` (`frontend/src/components/AttendanceLocationMap.jsx`) fits inside the modal's new `max-h-[90vh] overflow-y-auto` (Task 2) without the map itself being cut off mid-render. If it overflows, fix by wrapping the map+legend block in the modal with appropriate spacing, not by changing the map's own fixed height (that's tuned for readability, per `docs/superpowers/plans/2026-07-24-gps-map-preview.md`).

- [ ] **Step 2: Verify `Toast` positioning at 375×812**

Read `frontend/src/components/feedback/Toast.jsx` to find what triggers/positions it (likely a fixed-position corner element). Find a real trigger in the app (check callers via `grep -rn "Toast" frontend/src/pages frontend/src/components | grep -v test`), reproduce it at 375×812, and screenshot. Confirm it doesn't overflow the viewport width or get clipped by another fixed element (e.g. the new mobile top bar from Task 1).

- [ ] **Step 3: Fix anything found, or confirm none**

Fix directly in the relevant file(s) and re-screenshot to confirm.

- [ ] **Step 4: Run tests**

Run: `cd frontend && npm test -- --run AttendanceDetailModal`
Run: `cd frontend && npm test -- --run feedback/Toast`
Then: `cd frontend && npm test -- --run` (full suite — this is the last task, confirm zero regressions across the entire audit).
Expected: all PASS.

- [ ] **Step 5: Commit (only if Steps 1-3 found something to fix)**

```bash
git add frontend/src/components/AttendanceDetailModal.jsx frontend/src/components/feedback/Toast.jsx
git commit -m "style: verify AttendanceDetailModal map and Toast positioning on mobile"
```
