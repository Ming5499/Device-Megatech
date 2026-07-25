/* @ds-bundle: {"format":4,"namespace":"FUWADesignSystem_a6529e","components":[{"name":"Card","sourcePath":"components/data-display/DataDisplay.jsx"},{"name":"KpiCard","sourcePath":"components/data-display/DataDisplay.jsx"},{"name":"Table","sourcePath":"components/data-display/DataDisplay.jsx"},{"name":"DeviceStatusDot","sourcePath":"components/data-display/DataDisplay.jsx"},{"name":"DataDisplay","sourcePath":"components/data-display/DataDisplay.jsx"},{"name":"Badge","sourcePath":"components/feedback/Feedback.jsx"},{"name":"ProgressBar","sourcePath":"components/feedback/Feedback.jsx"},{"name":"Toast","sourcePath":"components/feedback/Feedback.jsx"},{"name":"Feedback","sourcePath":"components/feedback/Feedback.jsx"},{"name":"Button","sourcePath":"components/forms/Button.jsx"},{"name":"Input","sourcePath":"components/forms/FormControls.jsx"},{"name":"Select","sourcePath":"components/forms/FormControls.jsx"},{"name":"Checkbox","sourcePath":"components/forms/FormControls.jsx"},{"name":"DayChip","sourcePath":"components/forms/FormControls.jsx"},{"name":"FormControls","sourcePath":"components/forms/FormControls.jsx"},{"name":"SidebarNav","sourcePath":"components/navigation/Navigation.jsx"},{"name":"PillTabs","sourcePath":"components/navigation/Navigation.jsx"},{"name":"Navigation","sourcePath":"components/navigation/Navigation.jsx"},{"name":"Modal","sourcePath":"components/overlays/Modal.jsx"}],"sourceHashes":{"components/data-display/DataDisplay.jsx":"66611733dff1","components/feedback/Feedback.jsx":"a8ecccefb9e4","components/forms/Button.jsx":"6b22a38d7647","components/forms/FormControls.jsx":"2e30121d8a4a","components/navigation/Navigation.jsx":"cc558b5c6d8c","components/overlays/Modal.jsx":"e363cfaa287b","ui_kits/attendance/Dashboard.jsx":"371688909f15","ui_kits/attendance/Devices.jsx":"542e08d30aa8","ui_kits/attendance/Employees.jsx":"77ab2737ca92","ui_kits/attendance/Kiosk.jsx":"0161d85f818d","ui_kits/attendance/data.js":"fc1babd5a577"},"inlinedExternals":[],"unexposedExports":[]} */

(() => {

const __ds_ns = (window.FUWADesignSystem_a6529e = window.FUWADesignSystem_a6529e || {});

const __ds_scope = {};

(__ds_ns.__errors = __ds_ns.__errors || []);

// components/data-display/DataDisplay.jsx
try { (() => {
function Card({
  children,
  style = {}
}) {
  return React.createElement('div', {
    style: {
      background: 'var(--bg-surface)',
      border: '1px solid var(--border-default)',
      borderRadius: 'var(--radius-xl)',
      padding: 20,
      boxShadow: 'var(--shadow-sm)',
      fontFamily: 'var(--font-body)',
      ...style
    }
  }, children);
}
function KpiCard({
  label,
  value,
  sub,
  color = 'var(--text-primary)'
}) {
  return React.createElement(Card, null, React.createElement('div', {
    style: {
      fontSize: 12.5,
      color: 'var(--text-tertiary)',
      fontWeight: 600
    }
  }, label), React.createElement('div', {
    style: {
      fontSize: 28,
      fontWeight: 800,
      marginTop: 8,
      color,
      fontFamily: 'var(--font-display)'
    }
  }, value), sub && React.createElement('div', {
    style: {
      fontSize: 12,
      color: 'var(--text-tertiary)',
      marginTop: 4
    }
  }, sub));
}
function Table({
  columns,
  rows
}) {
  return React.createElement('div', {
    style: {
      background: '#fff',
      border: '1px solid var(--border-default)',
      borderRadius: 'var(--radius-xl)',
      overflow: 'hidden',
      fontFamily: 'var(--font-body)'
    }
  }, React.createElement('div', {
    style: {
      display: 'grid',
      gridTemplateColumns: columns.map(c => c.width || '1fr').join(' '),
      padding: '12px 20px',
      fontSize: 12,
      fontWeight: 700,
      color: 'var(--text-tertiary)',
      letterSpacing: '.02em',
      borderBottom: '1px solid var(--bg-surface-sunken)'
    }
  }, columns.map(c => React.createElement('div', {
    key: c.key
  }, c.label))), rows.map((row, i) => React.createElement('div', {
    key: i,
    style: {
      display: 'grid',
      gridTemplateColumns: columns.map(c => c.width || '1fr').join(' '),
      padding: '12px 20px',
      fontSize: 13.5,
      borderBottom: i < rows.length - 1 ? '1px solid var(--bg-surface-sunken)' : 'none',
      alignItems: 'center',
      transition: 'background var(--duration-fast)'
    },
    onMouseEnter: e => e.currentTarget.style.background = 'var(--bg-app)',
    onMouseLeave: e => e.currentTarget.style.background = 'transparent'
  }, columns.map(c => React.createElement('div', {
    key: c.key
  }, row[c.key])))));
}
function DeviceStatusDot({
  online,
  label
}) {
  return React.createElement('div', {
    style: {
      display: 'inline-flex',
      alignItems: 'center',
      gap: 6,
      fontSize: 13,
      fontWeight: 600,
      color: online ? 'var(--color-success)' : 'var(--color-danger)',
      fontFamily: 'var(--font-body)'
    }
  }, React.createElement('span', {
    style: {
      width: 7,
      height: 7,
      borderRadius: '50%',
      background: online ? 'var(--color-success)' : 'var(--color-danger)',
      flexShrink: 0
    }
  }), label || (online ? 'Online' : 'Offline'));
}
function DataDisplay() {
  return null;
}
Object.assign(__ds_scope, { Card, KpiCard, Table, DeviceStatusDot, DataDisplay });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/data-display/DataDisplay.jsx", error: String((e && e.message) || e) }); }

// components/feedback/Feedback.jsx
try { (() => {
const TONES = {
  success: {
    bg: 'var(--color-success-tint)',
    fg: '#1B7A34'
  },
  warning: {
    bg: 'var(--color-warning-tint)',
    fg: '#8A6D1A'
  },
  danger: {
    bg: 'var(--color-danger-tint)',
    fg: 'var(--color-danger)'
  },
  neutral: {
    bg: 'var(--bg-surface-sunken)',
    fg: 'var(--text-secondary)'
  },
  info: {
    bg: '#E4EEFC',
    fg: '#2563EB'
  }
};
function Badge({
  tone = 'neutral',
  children
}) {
  const t = TONES[tone] || TONES.neutral;
  return React.createElement('span', {
    style: {
      padding: '3px 10px',
      borderRadius: 'var(--radius-pill)',
      fontSize: 12,
      fontWeight: 600,
      background: t.bg,
      color: t.fg,
      fontFamily: 'var(--font-body)',
      display: 'inline-block'
    }
  }, children);
}
function ProgressBar({
  value = 0,
  tone = 'success'
}) {
  const color = tone === 'warning' ? 'var(--color-warning)' : tone === 'danger' ? 'var(--color-danger)' : 'var(--color-primary)';
  return React.createElement('div', {
    style: {
      height: 7,
      background: 'var(--bg-surface-sunken)',
      borderRadius: 'var(--radius-pill)',
      overflow: 'hidden'
    }
  }, React.createElement('div', {
    style: {
      height: '100%',
      width: `${value}%`,
      background: color,
      borderRadius: 'var(--radius-pill)',
      transition: 'width var(--duration-slow) var(--ease-standard)'
    }
  }));
}
function Toast({
  message,
  visible
}) {
  return React.createElement('div', {
    style: {
      position: 'fixed',
      bottom: 24,
      left: '50%',
      transform: `translateX(-50%) translateY(${visible ? '0' : '12px'})`,
      opacity: visible ? 1 : 0,
      pointerEvents: 'none',
      background: 'var(--ink-900)',
      color: '#fff',
      padding: '12px 20px',
      borderRadius: 'var(--radius-lg)',
      fontSize: 13.5,
      fontFamily: 'var(--font-body)',
      boxShadow: 'var(--shadow-lg)',
      transition: 'all var(--duration-slow) var(--ease-standard)'
    }
  }, message);
}
function Feedback() {
  return null;
}
Object.assign(__ds_scope, { Badge, ProgressBar, Toast, Feedback });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/feedback/Feedback.jsx", error: String((e && e.message) || e) }); }

// components/forms/Button.jsx
try { (() => {
const VARIANTS = {
  primary: {
    bg: 'var(--color-primary)',
    hoverBg: 'var(--color-primary-hover)',
    color: '#fff',
    border: 'transparent'
  },
  secondary: {
    bg: '#fff',
    hoverBg: 'var(--bg-surface-sunken)',
    color: 'var(--text-primary)',
    border: 'var(--border-default)'
  },
  warning: {
    bg: 'var(--color-warning)',
    hoverBg: 'var(--yellow-700)',
    color: 'var(--ink-900)',
    border: 'transparent'
  },
  danger: {
    bg: 'var(--color-danger)',
    hoverBg: 'var(--color-danger-hover)',
    color: '#fff',
    border: 'transparent'
  },
  ghost: {
    bg: 'transparent',
    hoverBg: 'var(--color-primary-tint)',
    color: 'var(--color-primary)',
    border: 'transparent'
  }
};
const SIZES = {
  md: '10px 18px',
  lg: '13px 22px'
};
function Button({
  variant = 'primary',
  size = 'md',
  disabled,
  icon,
  children,
  onClick
}) {
  const v = VARIANTS[variant] || VARIANTS.primary;
  const [hover, setHover] = React.useState(false);
  return React.createElement('button', {
    onClick,
    disabled,
    onMouseEnter: () => setHover(true),
    onMouseLeave: () => setHover(false),
    style: {
      display: 'inline-flex',
      alignItems: 'center',
      gap: 8,
      justifyContent: 'center',
      padding: SIZES[size] || SIZES.md,
      borderRadius: 'var(--radius-lg)',
      border: v.border === 'transparent' ? 'none' : `1px solid ${v.border}`,
      background: disabled ? 'var(--bg-surface-sunken)' : hover ? v.hoverBg : v.bg,
      color: disabled ? 'var(--text-tertiary)' : v.color,
      fontFamily: 'var(--font-body)',
      fontWeight: 600,
      fontSize: 13.5,
      cursor: disabled ? 'not-allowed' : 'pointer',
      boxShadow: variant === 'primary' && !disabled ? 'var(--shadow-sm)' : 'none',
      transition: 'background var(--duration-fast) var(--ease-standard)'
    }
  }, icon, children);
}
Object.assign(__ds_scope, { Button });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/forms/Button.jsx", error: String((e && e.message) || e) }); }

// components/forms/FormControls.jsx
try { (() => {
function Input({
  label,
  placeholder,
  value,
  onChange,
  type = 'text'
}) {
  const [focus, setFocus] = React.useState(false);
  return React.createElement('div', {
    style: {
      display: 'flex',
      flexDirection: 'column',
      gap: 6,
      fontFamily: 'var(--font-body)'
    }
  }, label && React.createElement('div', {
    style: {
      fontSize: 12.5,
      color: 'var(--text-tertiary)',
      fontWeight: 600
    }
  }, label), React.createElement('input', {
    type,
    placeholder,
    value,
    onChange,
    onFocus: () => setFocus(true),
    onBlur: () => setFocus(false),
    style: {
      padding: '10px 12px',
      borderRadius: 'var(--radius-lg)',
      border: `1px solid ${focus ? 'var(--color-primary)' : 'var(--border-default)'}`,
      fontSize: 13.5,
      fontFamily: 'inherit',
      outline: 'none',
      boxShadow: focus ? 'var(--shadow-focus)' : 'none',
      transition: 'box-shadow var(--duration-fast) var(--ease-standard), border-color var(--duration-fast)'
    }
  }));
}
function Select({
  label,
  value,
  onChange,
  options = []
}) {
  return React.createElement('div', {
    style: {
      display: 'flex',
      flexDirection: 'column',
      gap: 6,
      fontFamily: 'var(--font-body)'
    }
  }, label && React.createElement('div', {
    style: {
      fontSize: 12.5,
      color: 'var(--text-tertiary)',
      fontWeight: 600
    }
  }, label), React.createElement('select', {
    value,
    onChange,
    style: {
      padding: '10px 12px',
      borderRadius: 'var(--radius-lg)',
      border: '1px solid var(--border-default)',
      fontSize: 13.5,
      fontFamily: 'inherit',
      background: '#fff'
    }
  }, options.map(o => React.createElement('option', {
    key: o.value,
    value: o.value
  }, o.label))));
}
function Checkbox({
  label,
  checked,
  onChange
}) {
  return React.createElement('label', {
    style: {
      display: 'flex',
      alignItems: 'center',
      gap: 8,
      fontFamily: 'var(--font-body)',
      fontSize: 13,
      cursor: 'pointer',
      color: 'var(--text-primary)'
    }
  }, React.createElement('input', {
    type: 'checkbox',
    checked,
    onChange,
    style: {
      width: 16,
      height: 16,
      accentColor: 'var(--color-primary)'
    }
  }), label);
}
function DayChip({
  label,
  active,
  onClick
}) {
  return React.createElement('div', {
    onClick,
    style: {
      width: 42,
      height: 34,
      borderRadius: 'var(--radius-lg)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      fontSize: 12.5,
      fontWeight: 600,
      cursor: 'pointer',
      fontFamily: 'var(--font-body)',
      background: active ? 'var(--color-primary-tint-strong)' : '#fff',
      color: active ? 'var(--color-primary)' : 'var(--text-secondary)',
      border: `1px solid ${active ? 'var(--color-primary)' : 'var(--border-default)'}`,
      transition: 'all var(--duration-fast) var(--ease-standard)'
    }
  }, label);
}
function FormControls() {
  return null;
}
Object.assign(__ds_scope, { Input, Select, Checkbox, DayChip, FormControls });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/forms/FormControls.jsx", error: String((e && e.message) || e) }); }

// components/navigation/Navigation.jsx
try { (() => {
function SidebarNav({
  items,
  activeId,
  onSelect,
  companyName = 'FUWA',
  userLine = ''
}) {
  return React.createElement('div', {
    style: {
      width: 'var(--sidebar-width)',
      flexShrink: 0,
      background: '#fff',
      borderRight: '1px solid var(--border-default)',
      display: 'flex',
      flexDirection: 'column',
      height: '100%',
      fontFamily: 'var(--font-body)'
    }
  }, React.createElement('div', {
    style: {
      padding: '20px 18px',
      display: 'flex',
      alignItems: 'center',
      gap: 10,
      borderBottom: '1px solid var(--bg-surface-sunken)'
    }
  }, React.createElement('div', {
    style: {
      width: 38,
      height: 38,
      borderRadius: 'var(--radius-lg)',
      background: 'var(--color-primary)',
      color: '#fff',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      fontWeight: 800,
      fontSize: 16,
      flexShrink: 0,
      fontFamily: 'var(--font-display)'
    }
  }, 'F'), React.createElement('div', {
    style: {
      minWidth: 0
    }
  }, React.createElement('div', {
    style: {
      fontWeight: 700,
      fontSize: 14,
      whiteSpace: 'nowrap',
      overflow: 'hidden',
      textOverflow: 'ellipsis'
    }
  }, companyName), userLine && React.createElement('div', {
    style: {
      fontSize: 12,
      color: 'var(--text-tertiary)',
      whiteSpace: 'nowrap',
      overflow: 'hidden',
      textOverflow: 'ellipsis'
    }
  }, userLine))), React.createElement('div', {
    style: {
      flex: 1,
      padding: '14px 12px',
      display: 'flex',
      flexDirection: 'column',
      gap: 2,
      overflowY: 'auto'
    }
  }, items.map(item => {
    const active = item.id === activeId;
    return React.createElement('div', {
      key: item.id,
      onClick: () => onSelect && onSelect(item.id),
      style: {
        display: 'flex',
        alignItems: 'center',
        gap: 10,
        padding: '9px 12px',
        borderRadius: 'var(--radius-md)',
        cursor: 'pointer',
        fontSize: 13.5,
        fontWeight: active ? 700 : 500,
        color: active ? 'var(--color-primary)' : 'var(--text-secondary)',
        background: active ? 'var(--color-primary-tint-strong)' : 'transparent',
        transition: 'background var(--duration-fast) var(--ease-standard)'
      }
    }, item.icon && React.createElement('i', {
      'data-lucide': item.icon,
      style: {
        width: 17,
        height: 17,
        flexShrink: 0
      }
    }), React.createElement('span', null, item.label));
  })));
}
function PillTabs({
  tabs,
  activeId,
  onSelect
}) {
  return React.createElement('div', {
    style: {
      display: 'inline-flex',
      flexWrap: 'wrap',
      background: 'var(--bg-surface-sunken)',
      borderRadius: 'var(--radius-lg)',
      padding: 4,
      gap: 2,
      fontFamily: 'var(--font-body)'
    }
  }, tabs.map(t => {
    const active = t.id === activeId;
    return React.createElement('div', {
      key: t.id,
      onClick: () => onSelect && onSelect(t.id),
      style: {
        padding: '8px 16px',
        borderRadius: 'var(--radius-md)',
        fontSize: 13,
        fontWeight: 600,
        cursor: 'pointer',
        background: active ? '#fff' : 'transparent',
        color: active ? 'var(--color-primary)' : 'var(--text-secondary)',
        boxShadow: active ? 'var(--shadow-xs)' : 'none',
        transition: 'all var(--duration-fast) var(--ease-standard)'
      }
    }, t.label);
  }));
}
function Navigation() {
  return null;
}
Object.assign(__ds_scope, { SidebarNav, PillTabs, Navigation });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/navigation/Navigation.jsx", error: String((e && e.message) || e) }); }

// components/overlays/Modal.jsx
try { (() => {
function Modal({
  open,
  title,
  children,
  onClose,
  footer
}) {
  if (!open) return null;
  return React.createElement('div', {
    style: {
      position: 'fixed',
      inset: 0,
      background: 'rgba(26,34,38,0.35)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      zIndex: 50
    },
    onClick: onClose
  }, React.createElement('div', {
    style: {
      background: '#fff',
      borderRadius: 'var(--radius-2xl)',
      padding: 24,
      minWidth: 420,
      boxShadow: 'var(--shadow-lg)',
      fontFamily: 'var(--font-body)'
    },
    onClick: e => e.stopPropagation()
  }, title && React.createElement('div', {
    style: {
      fontSize: 'var(--text-heading-sm)',
      fontWeight: 700,
      marginBottom: 16,
      fontFamily: 'var(--font-display)'
    }
  }, title), children, footer && React.createElement('div', {
    style: {
      display: 'flex',
      justifyContent: 'flex-end',
      gap: 10,
      marginTop: 20
    }
  }, footer)));
}
Object.assign(__ds_scope, { Modal });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/overlays/Modal.jsx", error: String((e && e.message) || e) }); }

// ui_kits/attendance/Dashboard.jsx
try { (() => {
function Dashboard() {
  const {
    KpiCard,
    Table,
    Badge
  } = window.FUWADesignSystem_a6529e;
  const {
    ATTENDANCE_TODAY,
    STATUS_META,
    SHIFTS,
    DEPARTMENTS
  } = window.FUWA_DATA;
  const deptDist = DEPARTMENTS.map((d, i) => ({
    ...d,
    count: [2, 3, 1, 1][i],
    pct: [35, 30, 20, 15][i]
  }));
  return /*#__PURE__*/React.createElement("div", null, /*#__PURE__*/React.createElement("div", {
    style: {
      marginBottom: 22
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 'var(--text-heading-lg)',
      fontWeight: 800,
      fontFamily: 'var(--font-display)'
    }
  }, "T\u1ED5ng quan"), /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 13,
      color: 'var(--text-tertiary)',
      marginTop: 2
    }
  }, "Th\u1EE9 T\u01B0, 10/06/2026")), /*#__PURE__*/React.createElement("div", {
    style: {
      display: 'grid',
      gridTemplateColumns: 'repeat(4,1fr)',
      gap: 16,
      marginBottom: 22
    }
  }, /*#__PURE__*/React.createElement(KpiCard, {
    label: "T\u1ED5ng nh\xE2n vi\xEAn",
    value: "42",
    sub: "+2 tu\u1EA7n n\xE0y",
    color: "var(--color-primary)"
  }), /*#__PURE__*/React.createElement(KpiCard, {
    label: "\u0110\xFAng gi\u1EDD h\xF4m nay",
    value: "31",
    sub: "74%",
    color: "var(--color-success)"
  }), /*#__PURE__*/React.createElement(KpiCard, {
    label: "\u0110i mu\u1ED9n h\xF4m nay",
    value: "9",
    sub: "21%",
    color: "var(--yellow-700)"
  }), /*#__PURE__*/React.createElement(KpiCard, {
    label: "L\xE0m remote h\xF4m nay",
    value: "3",
    sub: "7%",
    color: "var(--text-secondary)"
  })), /*#__PURE__*/React.createElement("div", {
    style: {
      display: 'grid',
      gridTemplateColumns: '1.4fr 1fr',
      gap: 16,
      marginBottom: 16,
      alignItems: 'start'
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      background: '#fff',
      border: '1px solid var(--border-default)',
      borderRadius: 'var(--radius-xl)',
      padding: 20,
      boxShadow: 'var(--shadow-sm)'
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      display: 'flex',
      justifyContent: 'space-between',
      marginBottom: 14
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 'var(--text-heading-sm)',
      fontWeight: 700,
      fontFamily: 'var(--font-display)'
    }
  }, "Ch\u1EA5m c\xF4ng h\xF4m nay"), /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 12.5,
      color: 'var(--color-primary)',
      fontWeight: 600,
      cursor: 'pointer'
    }
  }, "Xem t\u1EA5t c\u1EA3 \u2192")), ATTENDANCE_TODAY.map((r, i) => /*#__PURE__*/React.createElement("div", {
    key: i,
    style: {
      display: 'flex',
      alignItems: 'center',
      gap: 12,
      padding: '9px 0',
      borderBottom: i < ATTENDANCE_TODAY.length - 1 ? '1px solid var(--bg-surface-sunken)' : 'none'
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      width: 32,
      height: 32,
      borderRadius: '50%',
      background: 'var(--color-primary-tint-strong)',
      color: 'var(--color-primary)',
      fontWeight: 700,
      fontSize: 12.5,
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      flexShrink: 0
    }
  }, r.initials), /*#__PURE__*/React.createElement("div", {
    style: {
      flex: 1,
      minWidth: 0
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      fontWeight: 600,
      fontSize: 13.5
    }
  }, r.name), /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 12,
      color: 'var(--text-tertiary)'
    }
  }, r.dept)), /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 13,
      color: 'var(--text-secondary)',
      width: 56,
      textAlign: 'right'
    }
  }, r.checkin), /*#__PURE__*/React.createElement(Badge, {
    tone: STATUS_META[r.status].tone
  }, STATUS_META[r.status].label)))), /*#__PURE__*/React.createElement("div", {
    style: {
      background: '#fff',
      border: '1px solid var(--border-default)',
      borderRadius: 'var(--radius-xl)',
      padding: 20,
      boxShadow: 'var(--shadow-sm)'
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 'var(--text-heading-sm)',
      fontWeight: 700,
      marginBottom: 14,
      fontFamily: 'var(--font-display)'
    }
  }, "Nh\xE2n s\u1EF1 theo ph\xF2ng ban"), deptDist.map(d => /*#__PURE__*/React.createElement("div", {
    key: d.id,
    style: {
      marginBottom: 14
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      display: 'flex',
      justifyContent: 'space-between',
      fontSize: 13,
      marginBottom: 6
    }
  }, /*#__PURE__*/React.createElement("span", {
    style: {
      fontWeight: 600
    }
  }, d.name), /*#__PURE__*/React.createElement("span", {
    style: {
      color: 'var(--text-tertiary)'
    }
  }, d.count, " ng\u01B0\u1EDDi")), /*#__PURE__*/React.createElement("div", {
    style: {
      height: 7,
      background: 'var(--bg-surface-sunken)',
      borderRadius: 'var(--radius-pill)',
      overflow: 'hidden'
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      height: '100%',
      width: d.pct + '%',
      background: 'var(--color-primary)',
      borderRadius: 'var(--radius-pill)'
    }
  })))))), /*#__PURE__*/React.createElement("div", {
    style: {
      background: '#fff',
      border: '1px solid var(--border-default)',
      borderRadius: 'var(--radius-xl)',
      padding: 20,
      boxShadow: 'var(--shadow-sm)'
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 'var(--text-heading-sm)',
      fontWeight: 700,
      marginBottom: 14,
      fontFamily: 'var(--font-display)'
    }
  }, "Ca l\xE0m \u0111ang \xE1p d\u1EE5ng"), /*#__PURE__*/React.createElement("div", {
    style: {
      display: 'grid',
      gridTemplateColumns: 'repeat(4,1fr)',
      gap: 14
    }
  }, SHIFTS.map(s => /*#__PURE__*/React.createElement("div", {
    key: s.id,
    style: {
      border: '1px solid var(--bg-surface-sunken)',
      borderRadius: 'var(--radius-lg)',
      padding: 14
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      fontWeight: 700,
      fontSize: 14
    }
  }, s.name), /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 12.5,
      color: 'var(--text-tertiary)',
      marginTop: 4
    }
  }, s.range), /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 12.5,
      color: 'var(--color-primary)',
      fontWeight: 600,
      marginTop: 8
    }
  }, s.count, " nh\xE2n vi\xEAn"))))));
}
window.Dashboard = Dashboard;
})(); } catch (e) { __ds_ns.__errors.push({ path: "ui_kits/attendance/Dashboard.jsx", error: String((e && e.message) || e) }); }

// ui_kits/attendance/Devices.jsx
try { (() => {
function Devices() {
  const {
    PillTabs,
    Button,
    DeviceStatusDot,
    ProgressBar
  } = window.FUWADesignSystem_a6529e;
  const {
    DEVICES,
    DEVICE_LOGS
  } = window.FUWA_DATA;
  const [sub, setSub] = React.useState('list');
  const offline = DEVICES.filter(d => !d.online).length;
  return /*#__PURE__*/React.createElement("div", null, /*#__PURE__*/React.createElement("div", {
    style: {
      display: 'flex',
      justifyContent: 'space-between',
      alignItems: 'center',
      marginBottom: 18
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 'var(--text-heading-lg)',
      fontWeight: 800,
      fontFamily: 'var(--font-display)'
    }
  }, "Thi\u1EBFt b\u1ECB"), offline > 0 && /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 12.5,
      color: 'var(--color-danger)',
      fontWeight: 600
    }
  }, offline, " thi\u1EBFt b\u1ECB offline")), /*#__PURE__*/React.createElement("div", {
    style: {
      marginBottom: 20
    }
  }, /*#__PURE__*/React.createElement(PillTabs, {
    tabs: [{
      id: 'list',
      label: 'Device List'
    }, {
      id: 'health',
      label: 'Device Health'
    }, {
      id: 'logs',
      label: 'Device Logs'
    }],
    activeId: sub,
    onSelect: setSub
  })), sub === 'list' && /*#__PURE__*/React.createElement("div", {
    style: {
      background: '#fff',
      border: '1px solid var(--border-default)',
      borderRadius: 'var(--radius-xl)',
      overflow: 'hidden',
      boxShadow: 'var(--shadow-sm)'
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      display: 'grid',
      gridTemplateColumns: '1.3fr 1.2fr 1.3fr 0.9fr 1.2fr 1.2fr',
      padding: '12px 20px',
      fontSize: 12,
      fontWeight: 700,
      color: 'var(--text-tertiary)',
      borderBottom: '1px solid var(--bg-surface-sunken)'
    }
  }, /*#__PURE__*/React.createElement("div", null, "T\xEAn"), /*#__PURE__*/React.createElement("div", null, "Lo\u1EA1i"), /*#__PURE__*/React.createElement("div", null, "IP:Port"), /*#__PURE__*/React.createElement("div", null, "Tr\u1EA1ng th\xE1i"), /*#__PURE__*/React.createElement("div", null, "\u0110\u1ED3ng b\u1ED9 cu\u1ED1i"), /*#__PURE__*/React.createElement("div", null, "Thao t\xE1c")), DEVICES.map((d, i) => /*#__PURE__*/React.createElement("div", {
    key: d.id,
    style: {
      display: 'grid',
      gridTemplateColumns: '1.3fr 1.2fr 1.3fr 0.9fr 1.2fr 1.2fr',
      padding: '12px 20px',
      fontSize: 13.5,
      alignItems: 'center',
      borderBottom: i < DEVICES.length - 1 ? '1px solid var(--bg-surface-sunken)' : 'none'
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      fontWeight: 600
    }
  }, d.name), /*#__PURE__*/React.createElement("div", {
    style: {
      color: 'var(--text-secondary)'
    }
  }, d.type), /*#__PURE__*/React.createElement("div", {
    style: {
      color: 'var(--text-secondary)',
      fontFamily: 'var(--font-mono)',
      fontSize: 12.5
    }
  }, d.ip, ":", d.port), /*#__PURE__*/React.createElement("div", null, /*#__PURE__*/React.createElement(DeviceStatusDot, {
    online: d.online
  })), /*#__PURE__*/React.createElement("div", {
    style: {
      color: 'var(--text-tertiary)',
      fontSize: 12.5
    }
  }, d.lastSync), /*#__PURE__*/React.createElement("div", {
    style: {
      display: 'flex',
      gap: 6
    }
  }, /*#__PURE__*/React.createElement(Button, {
    variant: "ghost",
    size: "md"
  }, "\u0110\u1ED3ng b\u1ED9"))))), sub === 'health' && /*#__PURE__*/React.createElement("div", {
    style: {
      display: 'grid',
      gridTemplateColumns: 'repeat(3,1fr)',
      gap: 16
    }
  }, [{
    l: 'Camera',
    v: 98,
    c: 'var(--color-success)'
  }, {
    l: 'Memory',
    v: 65,
    c: 'var(--color-primary)'
  }, {
    l: 'CPU',
    v: 20,
    c: 'var(--yellow-600)'
  }].map(m => /*#__PURE__*/React.createElement("div", {
    key: m.l,
    style: {
      background: '#fff',
      border: '1px solid var(--border-default)',
      borderRadius: 'var(--radius-xl)',
      padding: 20,
      boxShadow: 'var(--shadow-sm)'
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 12.5,
      color: 'var(--text-tertiary)',
      fontWeight: 600
    }
  }, m.l), /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 26,
      fontWeight: 800,
      marginTop: 8,
      color: m.c,
      fontFamily: 'var(--font-display)'
    }
  }, m.v, "%"), /*#__PURE__*/React.createElement("div", {
    style: {
      marginTop: 10
    }
  }, /*#__PURE__*/React.createElement(ProgressBar, {
    value: m.v,
    tone: "success"
  }))))), sub === 'logs' && /*#__PURE__*/React.createElement("div", {
    style: {
      background: '#fff',
      border: '1px solid var(--border-default)',
      borderRadius: 'var(--radius-xl)',
      overflow: 'hidden',
      boxShadow: 'var(--shadow-sm)'
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      display: 'grid',
      gridTemplateColumns: '0.7fr 1.3fr 1.3fr 1.2fr 0.9fr',
      padding: '12px 20px',
      fontSize: 12,
      fontWeight: 700,
      color: 'var(--text-tertiary)',
      borderBottom: '1px solid var(--bg-surface-sunken)'
    }
  }, /*#__PURE__*/React.createElement("div", null, "Gi\u1EDD"), /*#__PURE__*/React.createElement("div", null, "Nh\xE2n vi\xEAn"), /*#__PURE__*/React.createElement("div", null, "S\u1EF1 ki\u1EC7n"), /*#__PURE__*/React.createElement("div", null, "Thi\u1EBFt b\u1ECB"), /*#__PURE__*/React.createElement("div", null, "K\u1EBFt qu\u1EA3")), DEVICE_LOGS.map((l, i) => /*#__PURE__*/React.createElement("div", {
    key: i,
    style: {
      display: 'grid',
      gridTemplateColumns: '0.7fr 1.3fr 1.3fr 1.2fr 0.9fr',
      padding: '12px 20px',
      fontSize: 13.5,
      alignItems: 'center',
      borderBottom: i < DEVICE_LOGS.length - 1 ? '1px solid var(--bg-surface-sunken)' : 'none'
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      color: 'var(--text-secondary)'
    }
  }, l.time), /*#__PURE__*/React.createElement("div", {
    style: {
      fontWeight: 600
    }
  }, l.employee), /*#__PURE__*/React.createElement("div", {
    style: {
      color: 'var(--text-secondary)'
    }
  }, l.event), /*#__PURE__*/React.createElement("div", {
    style: {
      color: 'var(--text-secondary)'
    }
  }, l.device), /*#__PURE__*/React.createElement("div", null, /*#__PURE__*/React.createElement("span", {
    style: {
      padding: '3px 10px',
      borderRadius: 'var(--radius-pill)',
      fontSize: 12,
      fontWeight: 600,
      background: l.ok ? 'var(--color-success-tint)' : 'var(--color-danger-tint)',
      color: l.ok ? '#1B7A34' : 'var(--color-danger)'
    }
  }, l.ok ? 'Thành công' : 'Thất bại'))))));
}
window.Devices = Devices;
})(); } catch (e) { __ds_ns.__errors.push({ path: "ui_kits/attendance/Devices.jsx", error: String((e && e.message) || e) }); }

// ui_kits/attendance/Employees.jsx
try { (() => {
function Employees() {
  const {
    Button,
    Input,
    Select,
    Modal,
    Badge
  } = window.FUWADesignSystem_a6529e;
  const {
    EMPLOYEES,
    DEPARTMENTS
  } = window.FUWA_DATA;
  const [open, setOpen] = React.useState(false);
  return /*#__PURE__*/React.createElement("div", null, /*#__PURE__*/React.createElement("div", {
    style: {
      display: 'flex',
      justifyContent: 'space-between',
      alignItems: 'center',
      marginBottom: 18
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 'var(--text-heading-lg)',
      fontWeight: 800,
      fontFamily: 'var(--font-display)'
    }
  }, "Nh\xE2n vi\xEAn"), /*#__PURE__*/React.createElement(Button, {
    variant: "primary",
    onClick: () => setOpen(true)
  }, "+ Th\xEAm nh\xE2n vi\xEAn")), /*#__PURE__*/React.createElement("div", {
    style: {
      background: '#fff',
      border: '1px solid var(--border-default)',
      borderRadius: 'var(--radius-xl)',
      padding: '18px 20px',
      marginBottom: 16,
      boxShadow: 'var(--shadow-sm)'
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 12.5,
      fontWeight: 700,
      color: 'var(--text-tertiary)',
      marginBottom: 10
    }
  }, "B\u1ED8 L\u1ECCC"), /*#__PURE__*/React.createElement("div", {
    style: {
      display: 'grid',
      gridTemplateColumns: '1.4fr 1fr 1fr',
      gap: 14
    }
  }, /*#__PURE__*/React.createElement(Input, {
    label: "T\xECm ki\u1EBFm",
    placeholder: "T\xEAn, ch\u1EE9c danh..."
  }), /*#__PURE__*/React.createElement(Select, {
    label: "Ph\xF2ng ban",
    value: "all",
    onChange: () => {},
    options: [{
      value: 'all',
      label: 'Tất cả'
    }, ...DEPARTMENTS.map(d => ({
      value: d.id,
      label: d.name
    }))]
  }), /*#__PURE__*/React.createElement(Select, {
    label: "Vai tr\xF2",
    value: "all",
    onChange: () => {},
    options: [{
      value: 'all',
      label: 'Tất cả'
    }, {
      value: 'HR',
      label: 'HR'
    }, {
      value: 'EMPLOYEE',
      label: 'Employee'
    }]
  }))), /*#__PURE__*/React.createElement("div", {
    style: {
      background: '#fff',
      border: '1px solid var(--border-default)',
      borderRadius: 'var(--radius-xl)',
      overflow: 'hidden',
      boxShadow: 'var(--shadow-sm)'
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      display: 'grid',
      gridTemplateColumns: '1.4fr 1fr 1fr 1.4fr 0.8fr 1fr',
      padding: '12px 20px',
      fontSize: 12,
      fontWeight: 700,
      color: 'var(--text-tertiary)',
      borderBottom: '1px solid var(--bg-surface-sunken)'
    }
  }, /*#__PURE__*/React.createElement("div", null, "H\u1ECD t\xEAn"), /*#__PURE__*/React.createElement("div", null, "Ph\xF2ng ban"), /*#__PURE__*/React.createElement("div", null, "Ca"), /*#__PURE__*/React.createElement("div", null, "Ch\u1EE9c danh"), /*#__PURE__*/React.createElement("div", null, "Remote"), /*#__PURE__*/React.createElement("div", null, "Vai tr\xF2")), EMPLOYEES.map((em, i) => /*#__PURE__*/React.createElement("div", {
    key: em.id,
    style: {
      display: 'grid',
      gridTemplateColumns: '1.4fr 1fr 1fr 1.4fr 0.8fr 1fr',
      padding: '12px 20px',
      fontSize: 13.5,
      alignItems: 'center',
      borderBottom: i < EMPLOYEES.length - 1 ? '1px solid var(--bg-surface-sunken)' : 'none'
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      fontWeight: 600
    }
  }, em.name), /*#__PURE__*/React.createElement("div", {
    style: {
      color: 'var(--text-secondary)'
    }
  }, em.dept), /*#__PURE__*/React.createElement("div", {
    style: {
      color: 'var(--text-secondary)'
    }
  }, em.shift), /*#__PURE__*/React.createElement("div", {
    style: {
      color: 'var(--text-secondary)'
    }
  }, em.title), /*#__PURE__*/React.createElement("div", null, em.remote ? /*#__PURE__*/React.createElement("span", {
    style: {
      color: 'var(--color-primary)',
      fontWeight: 600
    }
  }, "C\xF3") : /*#__PURE__*/React.createElement("span", {
    style: {
      color: 'var(--text-tertiary)'
    }
  }, "\u2014")), /*#__PURE__*/React.createElement("div", null, /*#__PURE__*/React.createElement(Badge, {
    tone: em.role === 'DIRECTOR' ? 'info' : em.role === 'HR' ? 'warning' : 'neutral'
  }, em.role))))), /*#__PURE__*/React.createElement(Modal, {
    open: open,
    title: "Th\xEAm nh\xE2n vi\xEAn",
    onClose: () => setOpen(false),
    footer: /*#__PURE__*/React.createElement(React.Fragment, null, /*#__PURE__*/React.createElement(Button, {
      variant: "secondary",
      onClick: () => setOpen(false)
    }, "Hu\u1EF7"), /*#__PURE__*/React.createElement(Button, {
      variant: "primary",
      onClick: () => setOpen(false)
    }, "L\u01B0u"))
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      display: 'grid',
      gridTemplateColumns: '1fr 1fr',
      gap: 14,
      minWidth: 400
    }
  }, /*#__PURE__*/React.createElement(Input, {
    label: "H\u1ECD t\xEAn",
    placeholder: "Nguy\u1EC5n V\u0103n A"
  }), /*#__PURE__*/React.createElement(Input, {
    label: "M\xE3 nh\xE2n vi\xEAn (Device ID)",
    placeholder: "007"
  }), /*#__PURE__*/React.createElement(Input, {
    label: "S\u1ED1 th\u1EBB / Fingerprint ID",
    placeholder: "RFID-00742"
  }), /*#__PURE__*/React.createElement(Select, {
    label: "Ph\xF2ng ban",
    value: "it",
    onChange: () => {},
    options: DEPARTMENTS.map(d => ({
      value: d.id,
      label: d.name
    }))
  }))));
}
window.Employees = Employees;
})(); } catch (e) { __ds_ns.__errors.push({ path: "ui_kits/attendance/Employees.jsx", error: String((e && e.message) || e) }); }

// ui_kits/attendance/Kiosk.jsx
try { (() => {
function Kiosk() {
  const [now, setNow] = React.useState(new Date());
  const [code, setCode] = React.useState('');
  const [mode, setMode] = React.useState('idle');
  const [result, setResult] = React.useState({
    name: '',
    msg: ''
  });
  React.useEffect(() => {
    const t = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(t);
  }, []);
  const DEMO = {
    '001': 'Hoàng Nguyên',
    '002': 'Trần Thị Hương',
    '003': 'Lê Minh Cường'
  };
  function resolve(action) {
    const name = DEMO[code.trim()];
    if (!name) {
      setMode('fail');
    } else {
      const time = now.toTimeString().slice(0, 5);
      setMode('success');
      setResult({
        name,
        msg: (action === 'in' ? 'Chấm công vào lúc ' : 'Chấm công ra lúc ') + time
      });
    }
    setTimeout(() => {
      setMode('idle');
      setCode('');
    }, 2500);
  }
  const pad = n => String(n).padStart(2, '0');
  const clock = pad(now.getHours()) + ':' + pad(now.getMinutes()) + ':' + pad(now.getSeconds());
  const weekdays = ['Chủ Nhật', 'Thứ Hai', 'Thứ Ba', 'Thứ Tư', 'Thứ Năm', 'Thứ Sáu', 'Thứ Bảy'];
  const dateLabel = weekdays[now.getDay()] + ', ' + pad(now.getDate()) + '/' + pad(now.getMonth() + 1) + '/' + now.getFullYear();
  let faceBg = '#111A2C',
    faceBorder = '#253046',
    faceColor = '#4B5563';
  if (mode === 'success') {
    faceBg = '#0F2A1B';
    faceBorder = 'var(--color-success)';
    faceColor = 'var(--color-success)';
  }
  if (mode === 'fail') {
    faceBg = '#2A1414';
    faceBorder = 'var(--color-danger)';
    faceColor = 'var(--color-danger)';
  }
  return /*#__PURE__*/React.createElement("div", {
    style: {
      minHeight: '100%',
      background: '#0B1220',
      color: '#fff',
      display: 'flex',
      flexDirection: 'column',
      alignItems: 'center',
      justifyContent: 'center',
      padding: 32,
      borderRadius: 'var(--radius-2xl)'
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      width: '100%',
      maxWidth: 460,
      textAlign: 'center'
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      gap: 10,
      marginBottom: 6
    }
  }, /*#__PURE__*/React.createElement("div", {
    style: {
      width: 34,
      height: 34,
      borderRadius: 'var(--radius-lg)',
      background: 'var(--color-primary)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      fontWeight: 800,
      fontFamily: 'var(--font-display)'
    }
  }, "F"), /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 16,
      fontWeight: 700,
      color: '#B9C2D6'
    }
  }, "FUWA \xB7 Kiosk ch\u1EA5m c\xF4ng")), /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 52,
      fontWeight: 800,
      letterSpacing: 1,
      margin: '20px 0 2px',
      fontFamily: 'var(--font-display)'
    }
  }, clock), /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 15,
      color: '#8A93A6',
      marginBottom: 28
    }
  }, dateLabel), /*#__PURE__*/React.createElement("div", {
    style: {
      width: 190,
      height: 190,
      borderRadius: '50%',
      margin: '0 auto 24px',
      background: faceBg,
      border: '4px solid ' + faceBorder,
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      transition: 'all .2s'
    }
  }, /*#__PURE__*/React.createElement("i", {
    "data-lucide": "user-round",
    style: {
      width: 70,
      height: 70,
      color: faceColor
    }
  })), mode === 'idle' && /*#__PURE__*/React.createElement(React.Fragment, null, /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 14,
      color: '#B9C2D6',
      marginBottom: 16
    }
  }, "Nh\u1EADp m\xE3 nh\xE2n vi\xEAn ho\u1EB7c qu\xE9t th\u1EBB / khu\xF4n m\u1EB7t"), /*#__PURE__*/React.createElement("input", {
    value: code,
    onChange: e => setCode(e.target.value),
    placeholder: "M\xE3 nh\xE2n vi\xEAn, VD: 003",
    style: {
      width: '100%',
      padding: '13px 16px',
      fontSize: 15,
      textAlign: 'center',
      borderRadius: 'var(--radius-xl)',
      border: '1px solid #253046',
      background: '#111A2C',
      color: '#fff',
      marginBottom: 14,
      boxSizing: 'border-box'
    }
  }), /*#__PURE__*/React.createElement("div", {
    style: {
      display: 'grid',
      gridTemplateColumns: '1fr 1fr',
      gap: 12
    }
  }, /*#__PURE__*/React.createElement("button", {
    onClick: () => resolve('in'),
    style: {
      padding: 15,
      background: 'var(--color-success)',
      color: '#fff',
      border: 'none',
      borderRadius: 'var(--radius-xl)',
      fontWeight: 700,
      fontSize: 15,
      cursor: 'pointer'
    }
  }, "Ch\u1EA5m c\xF4ng V\xC0O"), /*#__PURE__*/React.createElement("button", {
    onClick: () => resolve('out'),
    style: {
      padding: 15,
      background: 'var(--color-primary)',
      color: '#fff',
      border: 'none',
      borderRadius: 'var(--radius-xl)',
      fontWeight: 700,
      fontSize: 15,
      cursor: 'pointer'
    }
  }, "Ch\u1EA5m c\xF4ng RA"))), mode === 'success' && /*#__PURE__*/React.createElement("div", null, /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 19,
      fontWeight: 800,
      color: 'var(--color-success)',
      marginBottom: 6
    }
  }, "\u2713 ", result.name), /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 13.5,
      color: '#B9C2D6'
    }
  }, result.msg)), mode === 'fail' && /*#__PURE__*/React.createElement("div", null, /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 19,
      fontWeight: 800,
      color: 'var(--color-danger)',
      marginBottom: 6
    }
  }, "\u2715 Kh\xF4ng nh\u1EADn di\u1EC7n \u0111\u01B0\u1EE3c"), /*#__PURE__*/React.createElement("div", {
    style: {
      fontSize: 13.5,
      color: '#B9C2D6'
    }
  }, "Vui l\xF2ng th\u1EED l\u1EA1i ho\u1EB7c li\xEAn h\u1EC7 HR"))));
}
window.Kiosk = Kiosk;
})(); } catch (e) { __ds_ns.__errors.push({ path: "ui_kits/attendance/Kiosk.jsx", error: String((e && e.message) || e) }); }

// ui_kits/attendance/data.js
try { (() => {
const DEPARTMENTS = [{
  id: 'sale',
  name: 'Kinh doanh'
}, {
  id: 'it',
  name: 'Công nghệ'
}, {
  id: 'marketing',
  name: 'Marketing'
}, {
  id: 'nhansu',
  name: 'Nhân sự'
}];
const SHIFTS = [{
  id: 's1',
  name: 'Ca hành chính',
  range: '08:30–18:30',
  count: 9
}, {
  id: 's2',
  name: 'Ca sáng',
  range: '08:30–12:00',
  count: 2
}, {
  id: 's3',
  name: 'Ca chiều',
  range: '13:30–18:30',
  count: 2
}, {
  id: 's4',
  name: 'Ca tối',
  range: '20:00–08:00',
  count: 1
}];
const EMPLOYEES = [{
  id: 'e1',
  name: 'Hoàng Nguyên',
  dept: 'Ban giám đốc',
  shift: 'Ca hành chính',
  title: 'Giám đốc điều hành',
  role: 'DIRECTOR',
  remote: true,
  initials: 'HN'
}, {
  id: 'e2',
  name: 'Trần Thị Hương',
  dept: 'Nhân sự',
  shift: 'Ca hành chính',
  title: 'Trưởng phòng Nhân sự',
  role: 'HR',
  remote: false,
  initials: 'TH'
}, {
  id: 'e3',
  name: 'Lê Minh Cường',
  dept: 'Kinh doanh',
  shift: 'Ca sáng',
  title: 'Trưởng nhóm Sales',
  role: 'EMPLOYEE',
  remote: false,
  initials: 'LC'
}, {
  id: 'e4',
  name: 'Lý Thị Kim',
  dept: 'Kinh doanh',
  shift: 'Ca chiều',
  title: 'Chuyên viên CSKH',
  role: 'EMPLOYEE',
  remote: false,
  initials: 'LK'
}, {
  id: 'e5',
  name: 'Vũ Thị Phương',
  dept: 'Công nghệ',
  shift: 'Ca hành chính',
  title: 'Frontend Developer',
  role: 'EMPLOYEE',
  remote: false,
  initials: 'VP'
}, {
  id: 'e6',
  name: 'Đặng Quốc Giang',
  dept: 'Công nghệ',
  shift: 'Ca tối',
  title: 'DevOps Engineer',
  role: 'EMPLOYEE',
  remote: false,
  initials: 'ĐG'
}, {
  id: 'e7',
  name: 'Phạm Thu Dung',
  dept: 'Marketing',
  shift: 'Ca hành chính',
  title: 'Chuyên viên Marketing',
  role: 'EMPLOYEE',
  remote: false,
  initials: 'PD'
}];
const ATTENDANCE_TODAY = [{
  initials: 'HN',
  name: 'Hoàng Nguyên',
  dept: 'Ban giám đốc',
  checkin: '08:20',
  status: 'ontime'
}, {
  initials: 'TH',
  name: 'Trần Thị Hương',
  dept: 'Nhân sự',
  checkin: '08:32',
  status: 'late'
}, {
  initials: 'LC',
  name: 'Lê Minh Cường',
  dept: 'Kinh doanh',
  checkin: '08:31',
  status: 'ontime'
}, {
  initials: 'LK',
  name: 'Lý Thị Kim',
  dept: 'Kinh doanh',
  checkin: '13:35',
  status: 'late'
}, {
  initials: 'VP',
  name: 'Vũ Thị Phương',
  dept: 'Công nghệ',
  checkin: '08:41',
  status: 'late'
}, {
  initials: 'ĐG',
  name: 'Đặng Quốc Giang',
  dept: 'Công nghệ',
  checkin: '20:05',
  status: 'ontime'
}];
const STATUS_META = {
  ontime: {
    label: 'Đúng giờ',
    tone: 'success'
  },
  late: {
    label: 'Muộn',
    tone: 'warning'
  },
  absent: {
    label: 'Vắng',
    tone: 'danger'
  },
  incomplete: {
    label: 'Chưa hoàn tất',
    tone: 'neutral'
  },
  manual: {
    label: 'Chấm tay',
    tone: 'info'
  }
};
const DEVICES = [{
  id: 'dv1',
  name: 'ZKT-Main',
  type: 'Attendance Machine',
  ip: '192.168.1.20',
  port: '4370',
  online: true,
  firmware: '2.3.1',
  lastSync: '10/06/2026 08:15'
}, {
  id: 'dv2',
  name: 'ZKT-Gate',
  type: 'Face Camera',
  ip: '192.168.1.21',
  port: '4370',
  online: false,
  firmware: '2.1.0',
  lastSync: '09/06/2026 18:40'
}, {
  id: 'dv3',
  name: 'SenseFace-01',
  type: 'AI Camera',
  ip: '192.168.1.22',
  port: '8000',
  online: true,
  firmware: '3.0.2',
  lastSync: '10/06/2026 09:15'
}];
const DEVICE_LOGS = [{
  time: '09:10',
  employee: 'Hoàng Nguyên',
  event: 'Face Success',
  device: 'ZKT-Main',
  ok: true
}, {
  time: '09:11',
  employee: 'Trần Thị Hương',
  event: 'Card Swipe',
  device: 'ZKT-Gate',
  ok: true
}, {
  time: '09:15',
  employee: '—',
  event: 'Unknown Face',
  device: 'SenseFace-01',
  ok: false
}];
window.FUWA_DATA = {
  DEPARTMENTS,
  SHIFTS,
  EMPLOYEES,
  ATTENDANCE_TODAY,
  STATUS_META,
  DEVICES,
  DEVICE_LOGS
};
})(); } catch (e) { __ds_ns.__errors.push({ path: "ui_kits/attendance/data.js", error: String((e && e.message) || e) }); }

__ds_ns.Card = __ds_scope.Card;

__ds_ns.KpiCard = __ds_scope.KpiCard;

__ds_ns.Table = __ds_scope.Table;

__ds_ns.DeviceStatusDot = __ds_scope.DeviceStatusDot;

__ds_ns.DataDisplay = __ds_scope.DataDisplay;

__ds_ns.Badge = __ds_scope.Badge;

__ds_ns.ProgressBar = __ds_scope.ProgressBar;

__ds_ns.Toast = __ds_scope.Toast;

__ds_ns.Feedback = __ds_scope.Feedback;

__ds_ns.Button = __ds_scope.Button;

__ds_ns.Input = __ds_scope.Input;

__ds_ns.Select = __ds_scope.Select;

__ds_ns.Checkbox = __ds_scope.Checkbox;

__ds_ns.DayChip = __ds_scope.DayChip;

__ds_ns.FormControls = __ds_scope.FormControls;

__ds_ns.SidebarNav = __ds_scope.SidebarNav;

__ds_ns.PillTabs = __ds_scope.PillTabs;

__ds_ns.Navigation = __ds_scope.Navigation;

__ds_ns.Modal = __ds_scope.Modal;

})();
