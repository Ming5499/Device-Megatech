import React from 'react';
export function Card({ children, style = {} }) {
  return React.createElement('div', { style: { background: 'var(--bg-surface)', border: '1px solid var(--border-default)', borderRadius: 'var(--radius-xl)', padding: 20, boxShadow: 'var(--shadow-sm)', fontFamily: 'var(--font-body)', ...style } }, children);
}
export function KpiCard({ label, value, sub, color = 'var(--text-primary)' }) {
  return React.createElement(Card, null,
    React.createElement('div', { style: { fontSize: 12.5, color: 'var(--text-tertiary)', fontWeight: 600 } }, label),
    React.createElement('div', { style: { fontSize: 28, fontWeight: 800, marginTop: 8, color, fontFamily: 'var(--font-display)' } }, value),
    sub && React.createElement('div', { style: { fontSize: 12, color: 'var(--text-tertiary)', marginTop: 4 } }, sub));
}
export function Table({ columns, rows }) {
  return React.createElement('div', { style: { background: '#fff', border: '1px solid var(--border-default)', borderRadius: 'var(--radius-xl)', overflow: 'hidden', fontFamily: 'var(--font-body)' } },
    React.createElement('div', { style: { display: 'grid', gridTemplateColumns: columns.map(c => c.width || '1fr').join(' '), padding: '12px 20px', fontSize: 12, fontWeight: 700, color: 'var(--text-tertiary)', letterSpacing: '.02em', borderBottom: '1px solid var(--bg-surface-sunken)' } },
      columns.map(c => React.createElement('div', { key: c.key }, c.label))),
    rows.map((row, i) => React.createElement('div', {
      key: i, style: { display: 'grid', gridTemplateColumns: columns.map(c => c.width || '1fr').join(' '), padding: '12px 20px', fontSize: 13.5, borderBottom: i < rows.length - 1 ? '1px solid var(--bg-surface-sunken)' : 'none', alignItems: 'center', transition: 'background var(--duration-fast)' },
      onMouseEnter: e => e.currentTarget.style.background = 'var(--bg-app)', onMouseLeave: e => e.currentTarget.style.background = 'transparent',
    }, columns.map(c => React.createElement('div', { key: c.key }, row[c.key])))));
}
export function DeviceStatusDot({ online, label }) {
  return React.createElement('div', { style: { display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 13, fontWeight: 600, color: online ? 'var(--color-success)' : 'var(--color-danger)', fontFamily: 'var(--font-body)' } },
    React.createElement('span', { style: { width: 7, height: 7, borderRadius: '50%', background: online ? 'var(--color-success)' : 'var(--color-danger)', flexShrink: 0 } }), label || (online ? 'Online' : 'Offline'));
}
export function DataDisplay() { return null; }
