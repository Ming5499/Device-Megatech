import React from 'react';
const VARIANTS = {
  primary: { bg: 'var(--color-primary)', hoverBg: 'var(--color-primary-hover)', color: '#fff', border: 'transparent' },
  secondary: { bg: '#fff', hoverBg: 'var(--bg-surface-sunken)', color: 'var(--text-primary)', border: 'var(--border-default)' },
  warning: { bg: 'var(--color-warning)', hoverBg: 'var(--yellow-700)', color: 'var(--ink-900)', border: 'transparent' },
  danger: { bg: 'var(--color-danger)', hoverBg: 'var(--color-danger-hover)', color: '#fff', border: 'transparent' },
  ghost: { bg: 'transparent', hoverBg: 'var(--color-primary-tint)', color: 'var(--color-primary)', border: 'transparent' },
};
const SIZES = { md: '10px 18px', lg: '13px 22px' };

export function Button({ variant = 'primary', size = 'md', disabled, icon, children, onClick }) {
  const v = VARIANTS[variant] || VARIANTS.primary;
  const [hover, setHover] = React.useState(false);
  return React.createElement('button', {
    onClick, disabled,
    onMouseEnter: () => setHover(true), onMouseLeave: () => setHover(false),
    style: {
      display: 'inline-flex', alignItems: 'center', gap: 8, justifyContent: 'center',
      padding: SIZES[size] || SIZES.md, borderRadius: 'var(--radius-lg)',
      border: v.border === 'transparent' ? 'none' : `1px solid ${v.border}`,
      background: disabled ? 'var(--bg-surface-sunken)' : (hover ? v.hoverBg : v.bg),
      color: disabled ? 'var(--text-tertiary)' : v.color,
      fontFamily: 'var(--font-body)', fontWeight: 600, fontSize: 13.5,
      cursor: disabled ? 'not-allowed' : 'pointer',
      boxShadow: variant === 'primary' && !disabled ? 'var(--shadow-sm)' : 'none',
      transition: 'background var(--duration-fast) var(--ease-standard)',
    },
  }, icon, children);
}
