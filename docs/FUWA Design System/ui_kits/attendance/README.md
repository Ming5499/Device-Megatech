# Attendance UI Kit

Click-through recreation of the FUWA attendance admin console + kiosk screen, re-themed from the `design_handoff_cham_cong/` HTML handoff onto the FUWA green/yellow palette. Composed entirely from `components/` primitives — `SidebarNav`, `KpiCard`, `Table`, `Badge`, `Button`, `Input`, `Select`, `Modal`, `PillTabs`, `DeviceStatusDot`, `ProgressBar`.

Screens: Dashboard (KPIs, today's attendance, department distribution, active shifts), Employees (filterable table + add-employee modal with Device ID/Fingerprint ID fields for ZKTeco mapping), Devices (Device List / Health / Logs sub-tabs), Kiosk (dark full-screen check-in screen for guards/receptionists).

Not recreated in this kit (present in the handoff, omit for brevity — same component set applies): Lịch chấm công (attendance calendar grid), Ca làm/Phòng ban/Cơ sở management, Báo cáo, Sync Center, Firmware, License, notification-bell dropdown, and the Vietnamese explanation-approval workflow. All would reuse `Table`, `Modal`, `PillTabs`, `Badge`, `ProgressBar` already built here.
