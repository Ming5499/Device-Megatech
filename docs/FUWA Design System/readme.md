# FUWA Design System

FUWA Technology is a Vietnamese enterprise software company building a **Device Integration Platform** for factories, warehouses, logistics companies, ports, and large enterprises: attendance, access control, AI cameras, barriers, visitor management, QR/RFID, vehicle & container recognition, and port automation. The first shipping product is a **workforce attendance system integrated with ZKTeco hardware terminals** (admin web console + a kiosk check-in screen for guards/receptionists).

This system must read as industrial enterprise software with a modern, premium finish — closer to Siemens/ABB/Honeywell/Zebra/Microsoft Fabric/Linear than a generic admin-dashboard template.

## Sources
- `design_handoff_cham_cong/` (local folder, read-only) — HTML/JS prototype handoff for the attendance product: `Admin_Web.dc.html` (admin console: dashboard, calendar, attendance log, employees, shifts/departments/sites, devices, reports, settings), `Kiosk_Screen.dc.html` (dark full-screen kiosk check-in), `Admin_Web_Standalone.html`, `README.md`. Vietnamese-language UI copy throughout; this is the structural/interaction ground truth for the Attendance product.
- Written brand brief supplied directly by the user (colors, personality, typography, component rules, motion, iconography) — this is the authority for visual styling and **overrides the handoff's blue (#2E6FF2) accent**, which predates the brand palette below.
- No Figma file, logo, or icon asset pack was attached.

## Product family
1. **Attendance (chấm công)** — shipping now. Admin web console + Kiosk screen. Source of the UI kit in `ui_kits/attendance/`.
2. **Access Control, AI Camera, Barrier, Visitor, QR, RFID, Vehicle/Container Recognition, Port Automation** — future modules described in the brief, not yet designed. They should reuse every token and component in this system so they feel like one platform as they ship.

## Index
- `styles.css` — root stylesheet, `@import`s everything in `tokens/`.
- `tokens/` — `colors.css`, `typography.css`, `spacing.css`, `effects.css` (shadow/radius/motion).
- `guidelines/` — foundation specimen cards (Colors, Type, Spacing, Brand groups in the Design System tab).
- `components/` — React primitives, grouped `forms/`, `feedback/`, `navigation/`, `data-display/`, `overlays/`.
- `ui_kits/attendance/` — click-through recreation of the Admin console + Kiosk screen.
- `assets/` — brand mark placeholder + icon note (see Iconography below).
- `SKILL.md` — Claude Code-compatible skill wrapper for this system.

## Components
`Button`, `FormControls` (`Input`, `Select`, `Checkbox`, `DayChip`), `Feedback` (`Badge`, `ProgressBar`, `Toast`), `Navigation` (`SidebarNav`, `PillTabs`), `DataDisplay` (`Card`, `KpiCard`, `Table`, `DeviceStatusDot`), `Modal`.

## Intentional additions
The handoff prototype is page-level HTML, not a component library, so components were factored out of its repeated patterns rather than copied from a source inventory: `Button`, `Input`, `Select`, `Checkbox`, `DayChip`, `Badge` (status pill), `ProgressBar`, `Toast`, `SidebarNav`, `PillTabs`, `Card`, `KpiCard`, `Table`, `DeviceStatusDot`, `Modal`. Every value (radii, padding, font sizes) is lifted directly from the handoff's inline styles, re-themed onto the green/yellow palette.

## Content fundamentals
- **Language**: product copy in the handoff is Vietnamese, addressed to internal ops staff (HR, directors, security guards) — direct, procedural, no marketing voice. Labels are short nouns/verbs: "Chấm công hôm nay" (Today's attendance), "Xem tất cả →" (View all), "+ Thêm nhân viên" (+ Add employee), "Đồng bộ" (Sync), "Vui lòng thử lại hoặc liên hệ HR" (Please try again or contact HR).
- **Tone**: calm, operational, matter-of-fact — an operations-center voice, not a consumer-app voice. Errors state the fact and the next step ("Không nhận diện được — vui lòng thử lại"), never blame the user.
- **Casing**: sentence case for everything (titles, buttons, table headers) — no ALL CAPS except tiny 11–12px eyebrow labels like "BỘ LỌC" (filters) and table column headers, which are small-caps-weight, letter-spaced, and muted (`--text-tertiary`).
- **Person**: system speaks in third person about entities ("Nhân viên", "Thiết bị") rather than "you/your" — this is operational software describing the state of the business, not a personal assistant.
- **Emoji**: not used as UI icons (brief explicitly bans them); a few status glyphs appear informally in the handoff (📍, 📡, 🖥️) — treat these as prototype shorthand to be replaced with Lucide icons in production, not brand voice.
- **English UI copy for this design system's specimens** follows the same rules: short imperative labels ("Sync device", "Add employee"), sentence case, no exclamation marks.

## Visual foundations
- **Color**: primary Natural Green `--color-primary` (#2E7D32) carries primary actions, active nav, links, focus rings. Secondary Golden Yellow (#F9A825) is reserved for warning-adjacent and secondary emphasis, never for large surfaces. Leaf Green (#66BB6A) is the lively accent for charts/highlights. Semantic success/warning/danger are distinct from brand green/yellow so status never gets confused with brand color. Backgrounds are quiet: app canvas `#F7F9F8`, cards pure white, borders a hairline `#E5E7EB` — the palette earns its "premium enterprise" read by staying almost monochrome and using green/yellow sparingly, as accents rather than backgrounds.
- **Type**: Plus Jakarta Sans for display/headings (rounded terminals give it a friendlier, less "Bootstrap" edge than Inter alone), Inter for UI text/body/tables/data at 12.5–15px. Generous line-height (1.45–1.65) and large heading sizes (22–34px) rather than heavy weight for hierarchy.
- **Spacing**: generous, breathing layout — card padding 18–24px, section gaps 16–22px, comfortable table row padding (12px vertical). Nothing cramped; this is a desktop operations console, not a mobile-dense list.
- **Backgrounds**: flat solid fills only — no gradients, no photography, no textures or patterns. The one dark surface in the whole system is the Kiosk screen (`#0B1220`), used because it's a wall-mounted/security-context display, not a general pattern.
- **Animation**: subtle only — hover/fade/slide, 150–250ms, standard ease-out. No bounce, no springs, no flashy entrances. Sidebar items, buttons, and modals fade/slide in; that's the ceiling.
- **Hover states**: primary buttons darken one step (`--color-primary-hover`); ghost/nav items gain a tinted background (`--color-primary-tint`); links darken. No lightening-on-hover.
- **Press/active**: darken one step further (`--color-primary-active`); no scale/shrink effects observed or desired — this is industrial software, not a touch-toy, except the Kiosk's two big touch buttons which do get a firm press-darken for touch feedback.
- **Borders & shadows**: 1px hairline borders (`--border-default #E5E7EB`) define cards more than shadow does; shadows are very soft and shallow (`--shadow-sm`, 2px blur ~6% opacity) — never a dramatic drop shadow. No inner shadows, no neumorphism.
- **Radius**: 10px on buttons/inputs, 12–14px on cards, pill (100px) on status badges/tabs/chips. Rounded but not bubbly — corners read "engineered," not "toy."
- **Transparency/blur**: none in the source; reserve backdrop blur only for a floating/sticky header if one is introduced later, and use sparingly.
- **Imagery**: none in the handoff (avatars are colored-initial circles, employee/logo photo slots are dashed-border upload placeholders). No stock photography anywhere — if imagery is needed later it should be original industrial/agricultural photography, warm-neutral toned, never stock-looking.
- **Layout**: fixed 264px left sidebar (white, hairline right border), sticky top-right notification bell, content column capped at 1400px with 28–32px page padding. Tables scroeninside rounded white containers with horizontal scroll on overflow rather than breaking the frame.

## Iconography
- The handoff draws every icon as **hand-rolled inline stroke SVG** (1.6–1.8px stroke, 24px viewBox, no fill) — sidebar nav glyphs, bell, chevrons, logout. No icon font, sprite sheet, or SVG asset pack ships with it, and no emoji are used as functional icons (a few appear informally as copy shorthand — 📍 location, 📡 remote, 🖥️ monitor — these should be replaced).
- The brand brief explicitly specifies **outline-style Lucide icons, no emoji**. Since the handoff has no reusable icon asset to copy, this system substitutes **Lucide (via CDN, `lucide-static`/`unpkg.com/lucide`)** at 1.75px stroke to match the handoff's stroke weight — flagged here as a substitution. `IconButton`-style usage: 16–20px icons, `currentColor` stroke, no fill, matching Lucide's default geometry.
- No logo file was provided anywhere in the attached materials. **No logo has been created for this system** — every place a mark would go (sidebar header, kiosk header, login) renders the wordmark "FUWA" as plain type instead. Please attach a logo file if one exists.

## Fonts
Plus Jakarta Sans and Inter are loaded via Google Fonts `@import` inside `tokens/typography.css` (no local font files were attached, so these ship as a live CDN import rather than bundled binaries). JetBrains Mono is included for device IDs/IP addresses/log timestamps (monospace data, not in the brief but a natural need for a device-integration console — flagged as an intentional addition).
