import React from 'react';
export function Input({ label, placeholder, value, onChange, type = 'text' }) {
  const [focus, setFocus] = React.useState(false);
  return React.createElement('div', { style: { display: 'flex', flexDirection: 'column', gap: 6, fontFamily: 'var(--font-body)' } },
    label && React.createElement('div', { style: { fontSize: 12.5, color: 'var(--text-tertiary)', fontWeight: 600 } }, label),
    React.createElement('input', {
      type, placeholder, value, onChange,
      onFocus: () => setFocus(true), onBlur: () => setFocus(false),
      style: {
        padding: '10px 12px', borderRadius: 'var(--radius-lg)',
        border: `1px solid ${focus ? 'var(--color-primary)' : 'var(--border-default)'}`,
        fontSize: 13.5, fontFamily: 'inherit', outline: 'none',
        boxShadow: focus ? 'var(--shadow-focus)' : 'none',
        transition: 'box-shadow var(--duration-fast) var(--ease-standard), border-color var(--duration-fast)',
      },
    }));
}
export function Select({ label, value, onChange, options = [] }) {
  return React.createElement('div', { style: { display: 'flex', flexDirection: 'column', gap: 6, fontFamily: 'var(--font-body)' } },
    label && React.createElement('div', { style: { fontSize: 12.5, color: 'var(--text-tertiary)', fontWeight: 600 } }, label),
    React.createElement('select', {
      value, onChange,
      style: { padding: '10px 12px', borderRadius: 'var(--radius-lg)', border: '1px solid var(--border-default)', fontSize: 13.5, fontFamily: 'inherit', background: '#fff' },
    }, options.map(o => React.createElement('option', { key: o.value, value: o.value }, o.label))));
}
export function Checkbox({ label, checked, onChange }) {
  return React.createElement('label', { style: { display: 'flex', alignItems: 'center', gap: 8, fontFamily: 'var(--font-body)', fontSize: 13, cursor: 'pointer', color: 'var(--text-primary)' } },
    React.createElement('input', { type: 'checkbox', checked, onChange, style: { width: 16, height: 16, accentColor: 'var(--color-primary)' } }), label);
}
export function DayChip({ label, active, onClick }) {
  return React.createElement('div', {
    onClick,
    style: {
      width: 42, height: 34, borderRadius: 'var(--radius-lg)', display: 'flex', alignItems: 'center', justifyContent: 'center',
      fontSize: 12.5, fontWeight: 600, cursor: 'pointer', fontFamily: 'var(--font-body)',
      background: active ? 'var(--color-primary-tint-strong)' : '#fff', color: active ? 'var(--color-primary)' : 'var(--text-secondary)',
      border: `1px solid ${active ? 'var(--color-primary)' : 'var(--border-default)'}`,
      transition: 'all var(--duration-fast) var(--ease-standard)',
    },
  }, label);
}
export function FormControls() { return null; }
