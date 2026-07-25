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
