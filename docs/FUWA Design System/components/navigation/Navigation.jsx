import React from 'react';
export function SidebarNav({ items, activeId, onSelect, companyName = 'FUWA', userLine = '' }) {
  return React.createElement('div', { style: { width: 'var(--sidebar-width)', flexShrink: 0, background: '#fff', borderRight: '1px solid var(--border-default)', display: 'flex', flexDirection: 'column', height: '100%', fontFamily: 'var(--font-body)' } },
    React.createElement('div', { style: { padding: '20px 18px', display: 'flex', alignItems: 'center', gap: 10, borderBottom: '1px solid var(--bg-surface-sunken)' } },
      React.createElement('div', { style: { width: 38, height: 38, borderRadius: 'var(--radius-lg)', background: 'var(--color-primary)', color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 800, fontSize: 16, flexShrink: 0, fontFamily: 'var(--font-display)' } }, 'F'),
      React.createElement('div', { style: { minWidth: 0 } },
        React.createElement('div', { style: { fontWeight: 700, fontSize: 14, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' } }, companyName),
        userLine && React.createElement('div', { style: { fontSize: 12, color: 'var(--text-tertiary)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' } }, userLine))),
    React.createElement('div', { style: { flex: 1, padding: '14px 12px', display: 'flex', flexDirection: 'column', gap: 2, overflowY: 'auto' } },
      items.map(item => {
        const active = item.id === activeId;
        return React.createElement('div', {
          key: item.id, onClick: () => onSelect && onSelect(item.id),
          style: { display: 'flex', alignItems: 'center', gap: 10, padding: '9px 12px', borderRadius: 'var(--radius-md)', cursor: 'pointer', fontSize: 13.5, fontWeight: active ? 700 : 500, color: active ? 'var(--color-primary)' : 'var(--text-secondary)', background: active ? 'var(--color-primary-tint-strong)' : 'transparent', transition: 'background var(--duration-fast) var(--ease-standard)' },
        }, item.icon && React.createElement('i', { 'data-lucide': item.icon, style: { width: 17, height: 17, flexShrink: 0 } }), React.createElement('span', null, item.label));
      })));
}
export function PillTabs({ tabs, activeId, onSelect }) {
  return React.createElement('div', { style: { display: 'inline-flex', flexWrap: 'wrap', background: 'var(--bg-surface-sunken)', borderRadius: 'var(--radius-lg)', padding: 4, gap: 2, fontFamily: 'var(--font-body)' } },
    tabs.map(t => {
      const active = t.id === activeId;
      return React.createElement('div', {
        key: t.id, onClick: () => onSelect && onSelect(t.id),
        style: { padding: '8px 16px', borderRadius: 'var(--radius-md)', fontSize: 13, fontWeight: 600, cursor: 'pointer', background: active ? '#fff' : 'transparent', color: active ? 'var(--color-primary)' : 'var(--text-secondary)', boxShadow: active ? 'var(--shadow-xs)' : 'none', transition: 'all var(--duration-fast) var(--ease-standard)' },
      }, t.label);
    }));
}
export function Navigation() { return null; }
