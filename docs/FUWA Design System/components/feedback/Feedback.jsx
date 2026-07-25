import React from 'react';
const TONES = {
  success: { bg: 'var(--color-success-tint)', fg: '#1B7A34' },
  warning: { bg: 'var(--color-warning-tint)', fg: '#8A6D1A' },
  danger: { bg: 'var(--color-danger-tint)', fg: 'var(--color-danger)' },
  neutral: { bg: 'var(--bg-surface-sunken)', fg: 'var(--text-secondary)' },
  info: { bg: '#E4EEFC', fg: '#2563EB' },
};
export function Badge({ tone = 'neutral', children }) {
  const t = TONES[tone] || TONES.neutral;
  return React.createElement('span', {
    style: { padding: '3px 10px', borderRadius: 'var(--radius-pill)', fontSize: 12, fontWeight: 600, background: t.bg, color: t.fg, fontFamily: 'var(--font-body)', display: 'inline-block' },
  }, children);
}
export function ProgressBar({ value = 0, tone = 'success' }) {
  const color = tone === 'warning' ? 'var(--color-warning)' : tone === 'danger' ? 'var(--color-danger)' : 'var(--color-primary)';
  return React.createElement('div', { style: { height: 7, background: 'var(--bg-surface-sunken)', borderRadius: 'var(--radius-pill)', overflow: 'hidden' } },
    React.createElement('div', { style: { height: '100%', width: `${value}%`, background: color, borderRadius: 'var(--radius-pill)', transition: 'width var(--duration-slow) var(--ease-standard)' } }));
}
export function Toast({ message, visible }) {
  return React.createElement('div', {
    style: {
      position: 'fixed', bottom: 24, left: '50%', transform: `translateX(-50%) translateY(${visible ? '0' : '12px'})`,
      opacity: visible ? 1 : 0, pointerEvents: 'none', background: 'var(--ink-900)', color: '#fff',
      padding: '12px 20px', borderRadius: 'var(--radius-lg)', fontSize: 13.5, fontFamily: 'var(--font-body)',
      boxShadow: 'var(--shadow-lg)', transition: 'all var(--duration-slow) var(--ease-standard)',
    },
  }, message);
}
export function Feedback() { return null; }
