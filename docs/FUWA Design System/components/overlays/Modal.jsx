import React from 'react';
export function Modal({ open, title, children, onClose, footer }) {
  if (!open) return null;
  return React.createElement('div', { style: { position: 'fixed', inset: 0, background: 'rgba(26,34,38,0.35)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 50 }, onClick: onClose },
    React.createElement('div', { style: { background: '#fff', borderRadius: 'var(--radius-2xl)', padding: 24, minWidth: 420, boxShadow: 'var(--shadow-lg)', fontFamily: 'var(--font-body)' }, onClick: e => e.stopPropagation() },
      title && React.createElement('div', { style: { fontSize: 'var(--text-heading-sm)', fontWeight: 700, marginBottom: 16, fontFamily: 'var(--font-display)' } }, title),
      children,
      footer && React.createElement('div', { style: { display: 'flex', justifyContent: 'flex-end', gap: 10, marginTop: 20 } }, footer)));
}
